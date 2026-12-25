# create topics:

cd ~/project1/bakong_real_time_payment_pipeline
docker compose exec redpanda rpk topic create payments.raw -p 3 -r 1
docker compose exec redpanda rpk topic create payments.dlq -p 1 -r 1
docker compose exec redpanda rpk topic list