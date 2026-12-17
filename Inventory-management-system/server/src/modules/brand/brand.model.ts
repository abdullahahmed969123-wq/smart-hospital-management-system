import { IBrand } from './brand.interface';
import OracleModel from '../../database/oracleModel';

const Brand = new OracleModel<IBrand>('brand');
export default Brand;
