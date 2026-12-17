import oracledb from 'oracledb';

let poolPromise: Promise<oracledb.Pool> | undefined;

export function toNodeConnectString(dsn: string) {
  if (!dsn.toLowerCase().startsWith('tcps://')) return dsn;

  const parsed = new URL(dsn);
  const serviceName = parsed.pathname.slice(1);
  if (
    parsed.protocol !== 'tcps:' ||
    !/^[A-Za-z0-9.-]+$/.test(parsed.hostname) ||
    !/^[A-Za-z0-9._$-]+$/.test(serviceName) ||
    !parsed.port ||
    parsed.username ||
    parsed.password ||
    parsed.search ||
    parsed.hash
  ) {
    throw new Error('ORACLE_DSN must be a TCPS URL with a host, port, and service name');
  }

  return `(DESCRIPTION=(ADDRESS=(PROTOCOL=TCPS)(HOST=${parsed.hostname})(PORT=${parsed.port}))(CONNECT_DATA=(SERVICE_NAME=${serviceName}))(SECURITY=(SSL_SERVER_DN_MATCH=YES)))`;
}

export async function getPool() {
  if (!poolPromise) {
    const required = ['ORACLE_USER', 'ORACLE_PASSWORD', 'ORACLE_DSN'];
    const missing = required.filter((name) => !process.env[name]);
    if (missing.length) {
      throw new Error(`Missing Oracle configuration: ${missing.join(', ')}`);
    }

    poolPromise = oracledb.createPool({
      user: process.env.ORACLE_USER,
      password: process.env.ORACLE_PASSWORD,
      connectString: process.env.ORACLE_NODE_DSN || toNodeConnectString(process.env.ORACLE_DSN!),
      poolMin: 1,
      poolMax: 4,
      poolIncrement: 1
    });
  }
  return poolPromise;
}

export async function getConnection() {
  return (await getPool()).getConnection();
}

export async function verifyOracleConnection() {
  const connection = await getConnection();
  try {
    await connection.execute('SELECT 1 FROM DUAL');
  } finally {
    await connection.close();
  }
}

export async function closeOraclePool() {
  const activePool = poolPromise;
  if (activePool) {
    const pool = await activePool;
    await pool.close(10);
    poolPromise = undefined;
  }
}
