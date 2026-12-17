import { ISale } from './sale.interface';
import OracleModel from '../../database/oracleModel';

const Sale = new OracleModel<ISale>('sale');
export default Sale;
