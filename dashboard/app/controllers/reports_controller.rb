class ReportsController < ActionController::Base
  def show
    path = ENV.fetch("TOKENWISE_USAGE_DB") { Rails.root.join("../tokenwise-usage.db").to_s }
    @users = @models = {}
    @savings = @unpriced = 0
    return unless File.file?(path)
    db = SQLite3::Database.new(path, readonly: true)
    db.busy_timeout = 3000
    return unless db.table_info("usage").any?
    db.transaction do
      @users = db.execute("SELECT user, SUM(cost_usd) FROM usage GROUP BY user ORDER BY 2 DESC").to_h
      @models = db.execute("SELECT model_id, SUM(cost_usd) FROM usage GROUP BY model_id ORDER BY 2 DESC").to_h
      if db.table_info("baseline").any?
        @savings, @unpriced = db.get_first_row(<<~SQL)
          SELECT COALESCE(SUM(b.usd - u.cost_usd), 0), COUNT(*) - COUNT(b.usd)
          FROM usage u LEFT JOIN baseline b ON b.usage_id = u.id
        SQL
      else
        @unpriced = db.get_first_value("SELECT COUNT(*) FROM usage")
      end
    end
  ensure
    db&.close
  end

  def turbo
    send_file File.join(Gem.loaded_specs.fetch("turbo-rails").full_gem_path,
                        "app/assets/javascripts/turbo.min.js"), type: "text/javascript", disposition: "inline"
  end
end
