import { IUser } from './user.interface';
import OracleModel from '../../database/oracleModel';

const User = new OracleModel<IUser>('user');
export default User;
