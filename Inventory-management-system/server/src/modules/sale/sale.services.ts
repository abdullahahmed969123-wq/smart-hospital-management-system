/* eslint-disable no-unsafe-finally */
/* eslint-disable @typescript-eslint/no-explicit-any */
import sortAndPaginatePipeline from '../../lib/sortAndPaginate.pipeline';
import BaseServices from '../baseServices';
import Sale from './sale.model';
import Product from '../product/product.model';
import CustomError from '../../errors/customError';

class SaleServices extends BaseServices<any> {
  constructor(model: any, modelName: string) {
    super(model, modelName);
  }

  async create(payload: any, userId: string) {
    const { productPrice, quantity } = payload;
    payload.user = userId;
    payload.totalPrice = productPrice * quantity;
    const product = await Product.findById(payload.product);

    if (!product || quantity > product.stock) {
      throw new CustomError(400, `${quantity} product(s) are not available in stock!`);
    }

    await Product.findByIdAndUpdate(product._id, { $inc: { stock: -quantity } });
    return this.model.create(payload);
  }

  async readAll(query: Record<string, unknown> = {}, userId: string) {
    const search = query.search ? String(query.search) : '';
    const data = await this.model.aggregate([
      {
        $match: {
          user: userId,
          $or: [
            { productName: { $regex: search, $options: 'i' } },
            { buyerName: { $regex: search, $options: 'i' } }
          ]
        }
      },
      ...sortAndPaginatePipeline(query)
    ]);
    const totalCount = await this.model.countDocuments({ user: userId });
    return { data, totalCount };
  }

  async readAllWeeks(userId: string) {
    return this.model.aggregate([
      { $match: { user: userId, date: { $exists: true, $ne: null } } },
      {
        $group: {
          _id: { week: { $isoWeek: '$date' }, year: { $isoWeekYear: '$date' } },
          totalQuantity: { $sum: '$quantity' },
          totalRevenue: { $sum: '$totalPrice' }
        }
      },
      { $sort: { '_id.year': 1, '_id.week': 1 } },
      { $project: { week: '$_id.week', year: '$_id.year', totalQuantity: 1, totalRevenue: 1, _id: 0 } }
    ]);
  }

  async readAllYearly(userId: string) {
    return this.model.aggregate([
      { $match: { user: userId, date: { $exists: true, $ne: null } } },
      {
        $group: {
          _id: { year: { $year: '$date' } },
          totalQuantity: { $sum: '$quantity' },
          totalRevenue: { $sum: '$totalPrice' }
        }
      },
      { $sort: { '_id.year': 1 } },
      { $project: { year: '$_id.year', totalQuantity: 1, totalRevenue: 1, _id: 0 } }
    ]);
  }

  async readAllDaily(userId: string) {
    return this.model.aggregate([
      { $match: { user: userId, date: { $exists: true, $ne: null } } },
      {
        $group: {
          _id: {
            day: { $dayOfMonth: '$date' },
            month: { $month: '$date' },
            year: { $year: '$date' }
          },
          totalQuantity: { $sum: '$quantity' },
          totalRevenue: { $sum: '$totalPrice' }
        }
      },
      { $sort: { '_id.year': 1, '_id.month': 1, '_id.day': 1 } },
      {
        $project: {
          day: '$_id.day',
          month: '$_id.month',
          year: '$_id.year',
          totalQuantity: 1,
          totalRevenue: 1,
          _id: 0
        }
      }
    ]);
  }

  async readAllMonths(userId: string) {
    return this.model.aggregate([
      { $match: { user: userId, date: { $exists: true, $ne: null } } },
      {
        $group: {
          _id: { month: { $month: '$date' }, year: { $year: '$date' } },
          totalQuantity: { $sum: '$quantity' },
          totalRevenue: { $sum: '$totalPrice' }
        }
      },
      { $sort: { '_id.year': 1, '_id.month': 1 } },
      { $project: { month: '$_id.month', year: '$_id.year', totalQuantity: 1, totalRevenue: 1, _id: 0 } }
    ]);
  }

  async read(id: string, userId: string) {
    await this._isExists(id);
    const sale = await this.model.findOne({ user: userId, _id: id });
    if (!sale) return null;
    const product = await Product.findById(sale.product);
    return { ...sale, product };
  }
}

const saleServices = new SaleServices(Sale, 'Sale');
export default saleServices;
