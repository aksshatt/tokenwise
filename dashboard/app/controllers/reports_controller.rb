require "csv"

class ReportsController < ActionController::Base
  def show
    path = ENV.fetch("TOKENWISE_USAGE_DB") { Rails.root.join("../tokenwise-usage.db").to_s }
    @users = @models = @teams = @categories = {}
    @providers = Hash.new(0)
    @budget_rows = []
    @feedback_rows = []
    @daily_spend = []
    @weekly_spend = []
    @spend_spike = nil
    @savings = @unpriced = @simple_advanced = 0
    return unless File.file?(path)
    db = SQLite3::Database.new(path, readonly: true)
    db.busy_timeout = 3000
    return unless db.table_info("usage").any?
    db.transaction do
      @users = db.execute("SELECT user, SUM(cost_usd) FROM usage GROUP BY user ORDER BY 2 DESC").to_h
      @models = db.execute("SELECT model_id, SUM(cost_usd) FROM usage GROUP BY model_id ORDER BY 2 DESC").to_h
      models = YAML.safe_load_file(Rails.root.join("../src/tokenwise/catalog.yaml")).fetch("models")
      provider_by_model = models.to_h { |model| [model.fetch("id"), model.fetch("provider", "unknown")] }
      @categories = db.execute(
        "SELECT category, SUM(cost_usd) FROM usage GROUP BY category ORDER BY 2 DESC"
      ).to_h
      db.execute("SELECT model_id, SUM(cost_usd) FROM usage GROUP BY model_id").each do |model, spend|
        @providers[provider_by_model.fetch(model, "unknown")] += spend
      end
      advanced_ids = models.select { |m| m["tier"] == "advanced" }.pluck("id")
      @simple_advanced = db.execute(<<~SQL).sum { |model, count| advanced_ids.include?(model) ? count : 0 }
        SELECT model_id, COUNT(*) FROM usage WHERE cache_hit = 0
        AND category IN ('grammar', 'rename') GROUP BY model_id
      SQL
      members = JSON.parse(ENV.fetch("TOKENWISE_TEAMS", "{}"))
      @teams = team_totals(@users, members)
      monthly = db.table_info("usage_time").empty? ? {} : db.execute(<<~SQL).to_h
        SELECT user, SUM(cost_usd) FROM usage JOIN usage_time ON usage_time.usage_id = usage.id
        WHERE recorded_at >= date('now', 'start of month') AND recorded_at < date('now', 'start of month', '+1 month')
        GROUP BY user
      SQL
      limits = JSON.parse(ENV.fetch("TOKENWISE_BUDGETS", "{}"))
      {"users" => monthly, "teams" => team_totals(monthly, members)}.each do |scope, totals|
        limits.fetch(scope, {}).each do |name, limit|
          next unless limit.is_a?(Numeric) && limit.positive?
          spend = totals.fetch(name, 0)
          threshold = [100, 80, 50].find { |pct| spend >= limit * pct / 100.0 }
          @budget_rows << [scope.singularize, name, spend, limit, threshold]
        end
      end
      if db.table_info("baseline").any?
        @savings, @unpriced = db.get_first_row(<<~SQL)
          SELECT COALESCE(SUM(b.usd - u.cost_usd), 0), COUNT(*) - COUNT(b.usd)
          FROM usage u LEFT JOIN baseline b ON b.usage_id = u.id
        SQL
      else
        @unpriced = db.get_first_value("SELECT COUNT(*) FROM usage")
      end
      unless db.table_info("feedback").empty?
        @feedback_rows = db.execute(<<~SQL).map do |model, category, helpful, retried, total|
          SELECT model_id, category, AVG(helpful) * 100, AVG(retried) * 100, COUNT(*)
          FROM feedback GROUP BY model_id, category ORDER BY model_id, category
        SQL
          [model, category, helpful.round, retried.round, total]
        end
      end
      unless db.table_info("usage_time").empty?
        @daily_spend = db.execute(<<~SQL)
          SELECT date(recorded_at), SUM(cost_usd)
          FROM usage JOIN usage_time ON usage_time.usage_id = usage.id
          WHERE recorded_at >= datetime('now', '-29 days')
          GROUP BY date(recorded_at) ORDER BY date(recorded_at)
        SQL
        @weekly_spend = db.execute(<<~SQL)
          SELECT date(recorded_at, 'weekday 0', '-6 days'), SUM(cost_usd)
          FROM usage JOIN usage_time ON usage_time.usage_id = usage.id
          WHERE recorded_at >= datetime('now', '-83 days')
          GROUP BY date(recorded_at, 'weekday 0', '-6 days')
          ORDER BY date(recorded_at, 'weekday 0', '-6 days')
        SQL
        recent_spend, baseline_spend = db.get_first_row(<<~SQL)
          SELECT
            COALESCE(SUM(CASE WHEN recorded_at >= datetime('now', '-6 days') THEN cost_usd END), 0),
            COALESCE(SUM(CASE WHEN recorded_at >= datetime('now', '-29 days')
                              AND recorded_at < datetime('now', '-6 days') THEN cost_usd END), 0)
          FROM usage JOIN usage_time ON usage_time.usage_id = usage.id
        SQL
        recent_daily_average = recent_spend / 7.0
        baseline_daily_average = baseline_spend / 23.0
        if baseline_daily_average.positive? && recent_daily_average >= baseline_daily_average * 2
          @spend_spike = (recent_daily_average / baseline_daily_average).round(1)
        end
      end
    end
  ensure
    db&.close
  end

  def export
    path = ENV.fetch("TOKENWISE_USAGE_DB") { Rails.root.join("../tokenwise-usage.db").to_s }
    rows = []
    if File.file?(path)
      db = SQLite3::Database.new(path, readonly: true)
      db.busy_timeout = 3000
      if db.table_info("usage").any?
        db.transaction do
          db.execute("SELECT user, SUM(cost_usd) FROM usage GROUP BY user ORDER BY 2 DESC").each do |name, spend|
            rows << ["User", name, spend]
          end
          db.execute("SELECT model_id, SUM(cost_usd) FROM usage GROUP BY model_id ORDER BY 2 DESC").each do |name, spend|
            rows << ["Model", name, spend]
          end
          db.execute("SELECT category, SUM(cost_usd) FROM usage GROUP BY category ORDER BY 2 DESC").each do |name, spend|
            rows << ["Category", name, spend]
          end
          provider_by_model = catalog_provider_map
          provider_spend = Hash.new(0)
          db.execute("SELECT model_id, SUM(cost_usd) FROM usage GROUP BY model_id").each do |model, spend|
            provider_spend[provider_by_model.fetch(model, "unknown")] += spend
          end
          provider_spend.sort_by { |_, spend| -spend }.each do |name, spend|
            rows << ["Provider", name, spend]
          end
        end
      end
    end
    csv = CSV.generate do |output|
      output << ["Dimension", "Name", "Spend USD"]
      rows.each { |dimension, name, spend| output << [dimension, safe_csv_name(name), spend] }
    end
    send_data csv, filename: "tokenwise-usage.csv", type: "text/csv; charset=utf-8"
  ensure
    db&.close
  end

  def monthly_export
    path = ENV.fetch("TOKENWISE_USAGE_DB") { Rails.root.join("../tokenwise-usage.db").to_s }
    rows = []
    if File.file?(path)
      db = SQLite3::Database.new(path, readonly: true)
      db.busy_timeout = 3000
      if db.table_info("usage").any? && !db.table_info("usage_time").empty?
        db.transaction do
          period_join = "JOIN usage_time ON usage_time.usage_id = usage.id"
          period = "recorded_at >= date('now', 'start of month') AND recorded_at < date('now', 'start of month', '+1 month')"
          %w[user model_id category].each do |column|
            label = {"user" => "User", "model_id" => "Model", "category" => "Category"}.fetch(column)
            db.execute("SELECT #{column}, SUM(cost_usd) FROM usage #{period_join} WHERE #{period} GROUP BY #{column} ORDER BY 2 DESC").each do |name, spend|
              rows << [label, name, spend]
            end
          end
          provider_by_model = catalog_provider_map
          provider_spend = Hash.new(0)
          db.execute("SELECT model_id, SUM(cost_usd) FROM usage #{period_join} WHERE #{period} GROUP BY model_id").each do |model, spend|
            provider_spend[provider_by_model.fetch(model, "unknown")] += spend
          end
          provider_spend.sort_by { |_, spend| -spend }.each do |name, spend|
            rows << ["Provider", name, spend]
          end
        end
      end
    end
    csv = CSV.generate do |output|
      output << ["Dimension", "Name", "Spend USD"]
      rows.each { |dimension, name, spend| output << [dimension, safe_csv_name(name), spend] }
    end
    send_data csv, filename: "tokenwise-usage-monthly-#{Time.now.utc.strftime('%Y-%m')}.csv", type: "text/csv; charset=utf-8"
  ensure
    db&.close
  end

  def turbo
    send_file File.join(Gem.loaded_specs.fetch("turbo-rails").full_gem_path,
                        "app/assets/javascripts/turbo.min.js"), type: "text/javascript", disposition: "inline"
  end

  private

  def team_totals(users, membership)
    users.each_with_object(Hash.new(0)) do |(user, cost), sums|
      sums[membership.fetch(user, "Unassigned")] += cost
    end
  end

  def catalog_provider_map
    YAML.safe_load_file(Rails.root.join("../src/tokenwise/catalog.yaml"))
      .fetch("models")
      .to_h { |model| [model.fetch("id"), model.fetch("provider", "unknown")] }
  end

  def safe_csv_name(name)
    return name unless name.is_a?(String) && name.match?(/\A[\u0000-\u0020]*[=+\-@]/)

    "'#{name}"
  end
end
