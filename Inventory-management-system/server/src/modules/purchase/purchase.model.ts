import { IPurchase } from './purchase.interface';
import OracleModel from '../../database/oracleModel';

const Purchase = new OracleModel<IPurchase>('purchase');
export default Purchase;
