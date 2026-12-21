# Sourced by the scripts below: start llama-server if it is not running yet, stop it on exit.
source scripts/config.sh
if ! curl -sf "http://127.0.0.1:$PORT/health" >/dev/null; then
  bash scripts/serve.sh >/tmp/snapsweep-llama.log 2>&1 &
  SERVER_PID=$!
  trap 'kill $SERVER_PID 2>/dev/null || true' EXIT
  echo -n "starting VisionPsy2 server"
  for _ in $(seq 1 120); do
    curl -sf "http://127.0.0.1:$PORT/health" >/dev/null && break
    kill -0 $SERVER_PID 2>/dev/null || { echo; tail -20 /tmp/snapsweep-llama.log; exit 1; }
    echo -n "."; sleep 1
  done
  echo " ready"
fi
