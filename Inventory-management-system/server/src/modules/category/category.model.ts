import { ICategory } from './category.interface';
import OracleModel from '../../database/oracleModel';

const Category = new OracleModel<ICategory>('category');
export default Category;
