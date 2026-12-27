#!/bin/sh
# Imports the demo workflow and publishes it so its webhook is live, then starts n8n.
set -e
n8n import:workflow --input=/workflows/skill-guard.workflow.json
n8n publish:workflow --id=SkillGuardDemo01
exec n8n start
