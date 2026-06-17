 #!/bin/bash

# run_gas.sh
#
# Rns the GAS app using the Gunicorn server for production environments

cd /opt/gas/web
source /opt/gas/web/.env
[[ -d /opt/gas/web/log ]] || mkdir /opt/gas/web/log
if [ ! -e /opt/gas/web/log/$GAS_LOG_FILE_NAME ]; then
    touch /opt/gas/web/log/$GAS_LOG_FILE_NAME;
fi
if [ "$1" = "console" ]; then
    LOG_TARGET=-
else
    LOG_TARGET=/opt/gas/web/log/$GAS_LOG_FILE_NAME
fi
/opt/gas/venv/bin/gunicorn \
  --log-file=$LOG_TARGET \
  --log-level=debug \
  --workers=$GUNICORN_WORKERS \
  --certfile="/opt/gas/fullchain.pem" \
  --keyfile="/opt/gas/privkey.pem" \
  --bind=$GAS_APP_HOST:$GAS_HOST_PORT gas:app
