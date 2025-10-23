run: ## Run the bot in production mode
	docker compose up --build -d --force-recreate && docker logs slopbot-slopbot-1 --follow

stop: ## Stop the bot
	docker compose down -v