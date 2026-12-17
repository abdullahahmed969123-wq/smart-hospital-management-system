import { ISeller } from './seller.interface';
import OracleModel from '../../database/oracleModel';

const Seller = new OracleModel<ISeller>('Seller');
export default Seller;
