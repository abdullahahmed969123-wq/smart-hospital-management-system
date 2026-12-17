/* eslint-disable @typescript-eslint/no-explicit-any */

const matchStagePipeline = (query: Record<string, unknown>, userId: string) => {
  let minPrice = 0;
  let maxPrice = Number.MAX_VALUE;

  if (query.minPrice) {
    minPrice = Number(query.minPrice);
  }

  if (query.maxPrice) {
    maxPrice = Number(query.maxPrice);
  }

  const fieldQuery: any = [{ user: userId }, { price: { $gte: minPrice, $lte: maxPrice } }];

  if (query.name) {
    fieldQuery.push({ name: { $regex: new RegExp(query.name as string, 'i') } });
  }

  if (query.category) {
    const isValidId = /^[a-f\d]{24}$/i.test(query.category as string);

    if (isValidId) {
      fieldQuery.push({ category: { $eq: query.category as string } });
    }
  }

  if (query.brand) {
    const isValidId = /^[a-f\d]{24}$/i.test(query.brand as string);

    if (isValidId) {
      fieldQuery.push({ brand: { $eq: query.brand as string } });
    }
  }

  return [
    {
      $match: {
        $and: [...fieldQuery]
      }
    }
  ];
};

export default matchStagePipeline;
