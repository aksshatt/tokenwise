ENV["BUNDLE_GEMFILE"] ||= File.expand_path("../Gemfile", __dir__)
require "bundler/setup"
require "rails"
require "action_controller/railtie"
require "action_view/railtie"
require "sqlite3"
require "turbo-rails"

module TokenWise
  class Dashboard < Rails::Application
    config.root = File.expand_path("..", __dir__)
    config.load_defaults 8.1
    config.eager_load = false
    config.secret_key_base = ENV.fetch("SECRET_KEY_BASE") { Rails.env.production? ? raise("Set SECRET_KEY_BASE") : "local-dashboard-development-only-" * 3 }
    config.hosts << "example.org" if Rails.env.test?
  end
end
Rails.application.initialize!
