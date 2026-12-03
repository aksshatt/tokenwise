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
    %w[priya claude-opus $1.2500 $1.7500 turbo-frame].each do |value|
      assert_includes last_response.body, value
    end
  end
end
