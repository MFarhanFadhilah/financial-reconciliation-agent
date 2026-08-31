#!/bin/bash
set -e

# Prompt for Anthropic API key first before processing anything
if [ -t 0 ] || [ -z "$ANTHROPIC_API_KEY" ]; then
  read -r -p "ANTHROPIC_API_KEY: " input_key
  input_key="$(echo "$input_key" | tr -d '\r\n ')"
  if [ -n "$input_key" ]; then
    export ANTHROPIC_API_KEY="$input_key"
  fi
fi

if [ -z "$ANTHROPIC_API_KEY" ]; then
  echo "Error: ANTHROPIC_API_KEY is not set."
  exit 1
fi

pip install -r requirements.txt

# 1. Generate synthetic GL ledger and bank statement data
python3 src/generate_data.py

# 2. Run deterministic matching engine
python3 src/match_engine.py

# 3. Run exception investigator agent
python3 src/investigate_exceptions.py