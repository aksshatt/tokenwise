Rails.application.routes.draw do
  root "reports#show"
  get "/reports.csv", to: "reports#export"
  get "/turbo.js", to: "reports#turbo"
end
