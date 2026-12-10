up:
	cp -n .env.example .env || true
	docker compose up -d --build
down:
	docker compose down
clean:
	docker compose down -v
scale:
	docker compose up -d --scale api=$(N) --no-recreate
	docker compose restart nginx
logs:
	docker compose logs -f api
test:
	cd app && pip install -r requirements.txt && pytest -q
load:
	for i in $$(seq 1 12); do curl -s localhost:8080/health; echo; done
