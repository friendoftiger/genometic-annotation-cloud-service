from gas import app

if __name__ == '__main__':
  app.run(
    host=app.config['GAS_APP_HOST'],
    port=app.config['GAS_HOST_PORT'],
  )

### EOF
