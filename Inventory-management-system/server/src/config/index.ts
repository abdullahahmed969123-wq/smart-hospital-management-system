import dotenv from 'dotenv';
import path from 'path';

dotenv.config({ path: path.join(process.cwd(), '.env') });

export default {
  nodeEnv: process.env.NODE_ENV,
  port: process.env.PORT || '8001',
  jwt_secret: process.env.JWT_SECRET
};
