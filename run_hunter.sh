#!/bin/bash
echo "=== START $(date) ===" >> /home/odroid/hunter_cron.log
docker exec -i rsshunter-fastapi python /code/app/models/hunter.py --limit 50 >> /home/odroid/hunter_cron.log 2>&1
echo "=== KONEC $(date) ===" >> /home/odroid/hunter_cron.log