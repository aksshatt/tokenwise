require "minitest/autorun"
require "rack/test"
require "sqlite3"
require "tmpdir"
ENV["RAILS_ENV"] = "test"
require_relative "../config/environment"

class DashboardTest < Minitest::Test
  include Rack::Test::Methods

  def app = Rails.application

  def setup
    @directory = Dir.mktmpdir
    ENV["TOKENWISE_USAGE_DB"] = File.join(@directory, "usage.db")
    db = SQLite3::Database.new(ENV.fetch("TOKENWISE_USAGE_DB"))
    db.execute_batch(<<~SQL)
      CREATE TABLE usage (id INTEGER PRIMARY KEY, user TEXT, category TEXT, model_id TEXT,
        input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL, cache_hit INTEGER, escalations INTEGER);
      CREATE TABLE baseline (usage_id INTEGER PRIMARY KEY, usd REAL);
      INSERT INTO usage VALUES (1, 'priya', 'grammar', 'claude-opus', 10, 20, 1.25, 0, 1);
      INSERT INTO baseline VALUES (1, 3);
    SQL
    db.close
  end

  def teardown
    ENV.delete("TOKENWISE_USAGE_DB")
    FileUtils.remove_entry(@directory)
  end

  def test_shows_usage_and_savings
    get "/"
    assert last_response.ok?, last_response.body[0,500]
    assert_includes last_response.body, "Download CSV"
    assert_includes last_response.body, "Download monthly CSV"
    %w[priya claude-opus $1.2500 $1.7500 turbo-frame].each do |value|
      assert_includes last_response.body, value
    end
  end

  def test_exports_user_and_model_spend_as_csv
    get "/reports.csv"

    assert last_response.ok?, last_response.body
    assert_includes last_response.headers["content-type"], "text/csv"
    assert_includes last_response.body, "Dimension,Name,Spend USD"
    assert_includes last_response.body, "User,priya,1.25"
    assert_includes last_response.body, "Model,claude-opus,1.25"
    assert_includes last_response.body, "Category,grammar,1.25"
    assert_includes last_response.body, "Provider,anthropic,1.25"
  end

  def test_shows_spend_by_category_and_provider
    get "/"

    assert last_response.ok?
    assert_includes last_response.body, "Spend by category"
    assert_includes last_response.body, "grammar"
    assert_includes last_response.body, "Spend by provider"
    assert_includes last_response.body, "anthropic"
  end

  def test_csv_escapes_formula_like_user_names
    SQLite3::Database.open(ENV.fetch("TOKENWISE_USAGE_DB")) do |db|
      db.execute(
        "INSERT INTO usage VALUES (2, ?, 'grammar', 'claude-haiku', 1, 1, 0.5, 0, 0)",
        ["=1+1"]
      )
    end

    get "/reports.csv"

    assert last_response.ok?
    assert_includes last_response.body, "User,'=1+1,0.5"
  end

  def test_monthly_csv_includes_only_dated_usage_from_the_current_utc_month
    SQLite3::Database.open(ENV.fetch("TOKENWISE_USAGE_DB")) do |db|
      db.execute_batch(<<~SQL)
        CREATE TABLE usage_time (usage_id INTEGER PRIMARY KEY, recorded_at TEXT);
        INSERT INTO usage_time VALUES (1, CURRENT_TIMESTAMP);
        INSERT INTO usage VALUES (2, 'rohan', 'docs', 'claude-haiku', 10, 20, 10, 0, 0);
        INSERT INTO usage_time VALUES (2, '2000-01-01 00:00:00');
      SQL
    end

    get "/reports/monthly.csv"

    assert last_response.ok?, last_response.body
    assert_includes last_response.headers["content-type"], "text/csv"
    assert_includes last_response.body, "User,priya,1.25"
    refute_includes last_response.body, "rohan"
    refute_includes last_response.body, "claude-haiku"
  end

  def test_team_budget_alert_uses_only_costs_in_current_month
    ENV["TOKENWISE_TEAMS"] = '{"priya":"Platform"}'
    ENV["TOKENWISE_BUDGETS"] = '{"teams":{"Platform":1.50},"users":{"priya":2.50}}'
    SQLite3::Database.open(ENV.fetch("TOKENWISE_USAGE_DB")) do |db|
      db.execute_batch(<<~SQL)
        CREATE TABLE usage_time (usage_id INTEGER PRIMARY KEY, recorded_at TEXT);
        INSERT INTO usage_time VALUES (1, CURRENT_TIMESTAMP);
        INSERT INTO usage SELECT 2, user, category, model_id, 0, 0, 10, 0, 0 FROM usage WHERE id=1;
        INSERT INTO usage_time VALUES (2, '2000-01-01');
      SQL
    end
    get "/"
    assert last_response.ok?
    assert_includes last_response.body, "Platform"
    assert_includes last_response.body, "$11.2500"
    assert_includes last_response.body, "80% threshold reached"
    assert_includes last_response.body, "50% threshold reached"
    refute_includes last_response.body, "100% threshold reached"
  ensure
    ENV.delete("TOKENWISE_TEAMS")
    ENV.delete("TOKENWISE_BUDGETS")
  end

  def test_flags_paid_advanced_completions_for_simple_tasks
    get "/"
    assert_includes last_response.body, "Simple tasks completed on an advanced model: 1"
  end

  def test_shows_helpfulness_and_retry_rates_by_model_and_category
    SQLite3::Database.open(ENV.fetch("TOKENWISE_USAGE_DB")) do |db|
      db.execute_batch(<<~SQL)
        CREATE TABLE feedback (id INTEGER PRIMARY KEY, user TEXT, model_id TEXT, category TEXT,
          helpful INTEGER, retried INTEGER, recorded_at TEXT);
        INSERT INTO feedback VALUES (1, 'priya', 'claude-haiku', 'grammar', 1, 0, CURRENT_TIMESTAMP);
        INSERT INTO feedback VALUES (2, 'rohan', 'claude-haiku', 'grammar', 0, 1, CURRENT_TIMESTAMP);
      SQL
    end

    get "/"

    assert last_response.ok?
    assert_includes last_response.body, "Answer feedback"
    assert_includes last_response.body, "claude-haiku · grammar"
    assert_includes last_response.body, "50% helpful"
    assert_includes last_response.body, "50% retried"
  end

  def test_shows_daily_spend_for_the_last_30_days
    SQLite3::Database.open(ENV.fetch("TOKENWISE_USAGE_DB")) do |db|
      db.execute_batch(<<~SQL)
        CREATE TABLE usage_time (usage_id INTEGER PRIMARY KEY, recorded_at TEXT);
        INSERT INTO usage_time VALUES (1, CURRENT_TIMESTAMP);
      SQL
    end

    get "/"

    assert last_response.ok?
    assert_includes last_response.body, "Daily spend · last 30 days"
    assert_includes last_response.body, "$1.2500"
  end

  def test_shows_weekly_spend_grouped_by_utc_monday
    SQLite3::Database.open(ENV.fetch("TOKENWISE_USAGE_DB")) do |db|
      db.execute_batch(<<~SQL)
        CREATE TABLE usage_time (usage_id INTEGER PRIMARY KEY, recorded_at TEXT);
        INSERT INTO usage_time VALUES (1, datetime(date('now', 'weekday 1', '-7 days'), '+12 hours'));
        INSERT INTO usage VALUES (2, 'rohan', 'docs', 'claude-haiku', 10, 20, 2.0, 0, 0);
        INSERT INTO usage_time VALUES (2, datetime(date('now', 'weekday 1', '-7 days'), '+1 day'));
        INSERT INTO usage VALUES (3, 'rohan', 'docs', 'claude-haiku', 10, 20, 8.0, 0, 0);
        INSERT INTO usage_time VALUES (3, '2000-01-01 00:00:00');
      SQL
    end

    get "/"

    assert last_response.ok?
    assert_includes last_response.body, "Weekly spend · last 12 weeks"
    assert_includes last_response.body, "$3.2500"
    refute_includes last_response.body, "$8.0000"
  end

  def test_warns_when_recent_average_spend_doubles_prior_period_average
    SQLite3::Database.open(ENV.fetch("TOKENWISE_USAGE_DB")) do |db|
      db.execute_batch(<<~SQL)
        CREATE TABLE usage_time (usage_id INTEGER PRIMARY KEY, recorded_at TEXT);
        INSERT INTO usage_time VALUES (1, datetime('now', '-1 day'));
        INSERT INTO usage VALUES (2, 'rohan', 'docs', 'claude-haiku', 10, 20, 100, 0, 0);
        INSERT INTO usage_time VALUES (2, datetime('now', '-2 days'));
        INSERT INTO usage VALUES (3, 'rohan', 'docs', 'claude-haiku', 10, 20, 1, 0, 0);
        INSERT INTO usage_time VALUES (3, datetime('now', '-10 days'));
      SQL
    end

    get "/"

    assert last_response.ok?
    assert_includes last_response.body, "Spend spike alert"
    assert_includes last_response.body, "Recent daily average is"
    assert_match(/\d+\.\d+× the previous 23-day daily average/, last_response.body)
  end
end
