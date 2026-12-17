import { IProduct } from './product.interface';
import OracleModel from '../../database/oracleModel';
import Brand from '../brand/brand.model';
import Category from '../category/category.model';
import Seller from '../seller/seller.model';

const Product = new OracleModel<IProduct>('product', {
  brand: Brand,
  category: Category,
  seller: Seller
});
export default Product;
