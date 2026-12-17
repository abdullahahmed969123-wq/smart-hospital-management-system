export interface IPurchase {
  user: string;
  seller: string;
  product: string;
  sellerName: string;
  productName: string;
  quantity: number;
  unitPrice: number;
  totalPrice: number;
  paid?: number;
}
