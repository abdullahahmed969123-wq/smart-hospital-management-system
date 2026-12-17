import { Server } from 'http';
import app from './app';
import config from './config';
import { verifyOracleConnection } from './database/oracle';

let server: Server;

async function main() {
  await verifyOracleConnection();
  server = app.listen(config.port, () => {
    process.stdout.write(`app is listening on port ${config.port}\n`);
  });
}

main().catch((error) => {
  process.stderr.write(`Unable to start the inventory service with Oracle: ${String(error)}\n`);
  process.exitCode = 1;
});

process.on('unhandledRejection', (err) => {
  process.stderr.write(`Unhandled rejection; shutting down: ${String(err)}\n`);
  if (server) {
    server.close(() => {
      process.exit(1);
    });
  }
  process.exit(1);
});

process.on('uncaughtException', (error) => {
  process.stderr.write(`Uncaught exception; shutting down: ${String(error)}\n`);
  process.exit(1);
});
