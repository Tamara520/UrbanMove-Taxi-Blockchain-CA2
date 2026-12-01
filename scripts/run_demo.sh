#!/usr/bin/env bash
# UrbanMove Taxi Services - CA2 demo runner
# Author: Tsolmon Jargalsaikhan (2024520)
# Usage: ./scripts/run_demo.sh   (Ganache must be running on port 7545)

set -e
cd "$(dirname "$0")/.."

echo "== UrbanMove Taxi CA2 demo =="

if ! curl -s -X POST -H "Content-Type: application/json" \
     --data '{"jsonrpc":"2.0","method":"eth_chainId","params":[],"id":1}' \
     http://127.0.0.1:7545 > /dev/null; then
  echo "Ganache is not running. Start it in another window with:"
  echo "  ganache -p 7545 --chain.chainId 1337 -a 10 -e 100 -d"
  exit 1
fi
echo "Ganache detected on 127.0.0.1:7545"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q -r requirements.txt

mkdir -p docs
python scripts/deploy_and_demo.py | tee docs/demo_output.txt
echo "Output saved to docs/demo_output.txt"
