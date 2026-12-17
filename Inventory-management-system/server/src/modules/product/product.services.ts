/* eslint-disable @typescript-eslint/no-explicit-any */
import sortAndPaginatePipeline from '../../lib/sortAndPaginate.pipeline';
import BaseServices from '../baseServices';
import Product from './product.model';
import matchStagePipeline from './product.aggregation.pipeline';
import CustomError from '../../errors/customError';
import Purchase from '../purchase/purchase.model';
import Seller from '../seller/seller.model';
import { IProduct } from './product.interface';

class ProductServices extends BaseServices<any> {
  constructor(model: any, modelName: string) {
    super(model, modelName);
  }

  async create(payload: IProduct, userId: string) {
    type ProductKey = keyof IProduct;
    (Object.keys(payload) as ProductKey[]).forEach((key) => {
      if (payload[key] === '') delete payload[key];
    });

    payload.user = userId;
    const seller = await Seller.findById(payload.seller);
    const product = await this.model.create(payload);
    await Purchase.create([{
      user: userId,
      seller: product.seller,
      product: product._id,
      sellerName: seller?.name,
      productName: product.name,
      quantity: Number(product.stock),
      unitPrice: Number(product.price),
      totalPrice: Number(product.stock) * Number(product.price)
    }]);
    return product;
  }

  async countTotalProduct(userId: string) {
    return this.model.aggregate([
      { $match: { user: userId } },
      { $group: { _id: null, totalQuantity: { $sum: '$stock' } } },
      { $project: { totalQuantity: 1, _id: 0 } }
    ]);
  }

  async readAll(query: Record<string, unknown> = {}, userId: string) {
    let data = await this.model.aggregate([
      ...matchStagePipeline(query, userId),
      ...sortAndPaginatePipeline(query)
    ]);
    const totalCount = await this.model.aggregate([
      ...matchStagePipeline(query, userId),
      { $group: { _id: null, total: { $sum: 1 } } },
      { $project: { _id: 0 } }
    ]);

    data = await this.model.populate(data, { path: 'category', select: '-__v -user' });
    data = await this.model.populate(data, { path: 'brand', select: '-__v -user' });
    data = await this.model.populate(data, {
      path: 'seller',
      select: '-__v -user -createdAt -updatedAt'
    });
    return { data, totalCount };
  }

  async read(id: string, userId: string) {
    await this._isExists(id);
    return this.model.findOne({ user: userId, _id: id });
  }

  async bulkDelete(payload: string[]) {
    return this.model.deleteMany({ _id: { $in: payload } });
  }

  async addToStock(id: string, payload: Pick<IProduct, 'seller' | 'stock'>, userId: string) {
    const seller = await Seller.findById(payload.seller);
    const product: any = await this.model.findByIdAndUpdate(
      id,
      { $inc: { stock: payload.stock } },
      { new: true }
    );
    if (!product) throw new CustomError(404, 'Product is not found!');
    await Purchase.create([{
      user: userId,
      seller: product.seller,
      product: product._id,
      sellerName: seller?.name,
      productName: product.name,
      quantity: Number(payload.stock),
      unitPrice: Number(product.price),
      totalPrice: Number(payload.stock) * Number(product.price)
    }]);
    return product;
  }
}

const productServices = new ProductServices(Product, 'Product');
export default productServices;
