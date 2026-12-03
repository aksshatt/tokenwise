Rails.application.routes.draw do
  root "reports#show"
  get "/turbo.js", to: "reports#turbo"
end
