/* eslint-disable @typescript-eslint/no-explicit-any */
import { randomBytes } from 'crypto';
import oracledb from 'oracledb';
import { getConnection } from './oracle';

export type OracleDocument<T> = T & {
  _id: string;
  createdAt: string;
  updatedAt: string;
  __v: number;
};

type Filter = Record<string, any>;
type RelationMap = Record<string, OracleModel<any>>;

const TABLE = 'HMS_STOCK';

function documentFromRow<T>(row: Record<string, any>, entityType: string): OracleDocument<T> | null {
  const raw = row.DOCUMENT_JSON;
  if (typeof raw !== 'string') {
    throw new Error('Oracle did not return DOCUMENT_JSON as text');
  }
  const document = JSON.parse(raw) as Record<string, any>;
  if (document._inventory_type !== entityType) return null;
  delete document._inventory_type;
  document._id = String(row.SOURCE_ID);
  return document as OracleDocument<T>;
}

function getPath(value: any, path: string): any {
  return path.split('.').reduce((current, part) => current?.[part], value);
}

function comparable(value: any): any {
  if (value instanceof Date) return value.getTime();
  if (value === null || value === undefined) return value;
  if (typeof value === 'object' && typeof value.toString === 'function') {
    return value.toString();
  }
  return value;
}

function matchesValue(actual: any, expected: any, exists: boolean): boolean {
  if (expected instanceof RegExp) return expected.test(String(actual ?? ''));
  if (!expected || typeof expected !== 'object' || expected instanceof Date) {
    return actual === expected || (actual != null && expected != null && String(actual) === String(expected));
  }

  for (const [operator, value] of Object.entries(expected)) {
    const left = comparable(actual);
    const right = comparable(value);
    switch (operator) {
      case '$eq':
        if (!(left === right || (left != null && right != null && String(left) === String(right)))) return false;
        break;
      case '$ne':
        if (left === right || (left != null && right != null && String(left) === String(right))) return false;
        break;
      case '$in':
        if (!(value as any[]).some((item) => String(item) === String(actual))) return false;
        break;
      case '$gte':
        if (!(left >= right)) return false;
        break;
      case '$lte':
        if (!(left <= right)) return false;
        break;
      case '$gt':
        if (!(left > right)) return false;
        break;
      case '$lt':
        if (!(left < right)) return false;
        break;
      case '$exists':
        if (Boolean(value) !== exists) return false;
        break;
      case '$regex': {
        const expression = value instanceof RegExp
          ? value
          : new RegExp(String(value), String(expected.$options || ''));
        if (!expression.test(String(actual ?? ''))) return false;
        break;
      }
      case '$options':
        break;
      default:
        throw new Error(`Unsupported Oracle document filter operator: ${operator}`);
    }
  }
  return true;
}

function matches(document: Record<string, any>, filter: Filter = {}): boolean {
  for (const [field, expected] of Object.entries(filter)) {
    if (field === '$and') {
      if (!(expected as Filter[]).every((part) => matches(document, part))) return false;
      continue;
    }
    if (field === '$or') {
      if (!(expected as Filter[]).some((part) => matches(document, part))) return false;
      continue;
    }
    const actual = field === '_id' ? document._id : getPath(document, field);
    if (!matchesValue(actual, expected, field === '_id' || field in document)) return false;
  }
  return true;
}

function dateParts(value: any) {
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) throw new Error(`Invalid date in Oracle document: ${value}`);
  return date;
}

function isoWeekParts(value: any) {
  const date = dateParts(value);
  const thursday = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  thursday.setUTCDate(thursday.getUTCDate() + 4 - (thursday.getUTCDay() || 7));
  const year = thursday.getUTCFullYear();
  const yearStart = new Date(Date.UTC(year, 0, 1));
  const week = Math.ceil(((thursday.getTime() - yearStart.getTime()) / 86400000 + 1) / 7);
  return { week, year };
}

function resolveExpression(expression: any, document: Record<string, any>): any {
  if (typeof expression === 'string' && expression.startsWith('$')) {
    return getPath(document, expression.slice(1));
  }
  if (!expression || typeof expression !== 'object' || expression instanceof Date) return expression;

  if ('$year' in expression) return dateParts(getPath(document, String(expression.$year).slice(1))).getUTCFullYear();
  if ('$month' in expression) return dateParts(getPath(document, String(expression.$month).slice(1))).getUTCMonth() + 1;
  if ('$dayOfMonth' in expression) return dateParts(getPath(document, String(expression.$dayOfMonth).slice(1))).getUTCDate();
  if ('$isoWeek' in expression) return isoWeekParts(getPath(document, String(expression.$isoWeek).slice(1))).week;
  if ('$isoWeekYear' in expression) return isoWeekParts(getPath(document, String(expression.$isoWeekYear).slice(1))).year;

  return Object.fromEntries(
    Object.entries(expression).map(([key, value]) => [key, resolveExpression(value, document)])
  );
}

function groupDocuments(documents: Record<string, any>[], group: Record<string, any>) {
  const groups = new Map<string, Record<string, any>>();
  for (const document of documents) {
    const id = resolveExpression(group._id, document);
    const key = JSON.stringify(id);
    let target = groups.get(key);
    if (!target) {
      target = { _id: id };
      for (const field of Object.keys(group)) {
        if (field !== '_id') target[field] = 0;
      }
      groups.set(key, target);
    }
    for (const [field, expression] of Object.entries(group)) {
      if (field === '_id') continue;
      if (!expression || typeof expression !== 'object' || !('$sum' in expression)) {
        throw new Error('Oracle document aggregation supports $sum accumulators only');
      }
      const source = expression.$sum;
      const value = source === 1 ? 1 : Number(resolveExpression(source, document) ?? 0);
      target[field] += value;
    }
  }
  return [...groups.values()];
}

function projectDocument(document: Record<string, any>, projection: Record<string, any>) {
  const result: Record<string, any> = {};
  for (const [field, expression] of Object.entries(projection)) {
    if (expression === 0) continue;
    if (expression === 1) {
      if (field in document) result[field] = document[field];
      continue;
    }
    result[field] = resolveExpression(expression, document);
  }
  if (!('_id' in projection) && '_id' in document) result._id = document._id;
  return result;
}

function sortDocuments(documents: Record<string, any>[], ordering: Record<string, 1 | -1>) {
  const fields = Object.entries(ordering);
  return documents.sort((left, right) => {
    for (const [field, direction] of fields) {
      const a = comparable(getPath(left, field));
      const b = comparable(getPath(right, field));
      if (a === b) continue;
      if (a == null) return -1 * direction;
      if (b == null) return 1 * direction;
      return (a < b ? -1 : 1) * direction;
    }
    return 0;
  });
}

export default class OracleModel<T extends object> {
  private readonly entityType: string;
  private readonly relations: RelationMap;

  constructor(entityType: string, relations: RelationMap = {}) {
    this.entityType = entityType;
    this.relations = relations;
  }

  private async readRows(sql: string, binds: Record<string, any>) {
    const connection = await getConnection();
    try {
      const result = await connection.execute(sql, binds, {
        outFormat: oracledb.OUT_FORMAT_OBJECT,
        fetchInfo: { DOCUMENT_JSON: { type: oracledb.STRING } }
      });
      return (result.rows || []) as Record<string, any>[];
    } finally {
      await connection.close();
    }
  }

  private async findAllDocuments(): Promise<OracleDocument<T>[]> {
    const rows = await this.readRows(
      `SELECT SOURCE_ID, DOCUMENT_JSON FROM ${TABLE} WHERE JSON_VALUE(DOCUMENT_JSON, '$._inventory_type') = :entityType`,
      { entityType: this.entityType }
    );
    return rows
      .map((row) => documentFromRow<T>(row, this.entityType))
      .filter((document): document is OracleDocument<T> => document !== null);
  }

  async findById(id: string): Promise<OracleDocument<T> | null> {
    const rows = await this.readRows(
      `SELECT SOURCE_ID, DOCUMENT_JSON FROM ${TABLE} WHERE SOURCE_ID = :sourceId`,
      { sourceId: id }
    );
    return rows.length ? documentFromRow<T>(rows[0], this.entityType) : null;
  }

  async findOne(filter: Filter = {}): Promise<OracleDocument<T> | null> {
    return (await this.findAllDocuments()).find((document) => matches(document, filter)) || null;
  }

  async find(filter: Filter = {}): Promise<OracleDocument<T>[]> {
    return (await this.findAllDocuments()).filter((document) => matches(document, filter));
  }

  async countDocuments(filter: Filter = {}): Promise<number> {
    return (await this.find(filter)).length;
  }

  // eslint-disable-next-line no-unused-vars
  async create(payload: Partial<T>): Promise<OracleDocument<T>>;
  // eslint-disable-next-line no-unused-vars
  async create(payload: Partial<T>[]): Promise<OracleDocument<T>[]>;
  async create(payload: Partial<T> | Partial<T>[]): Promise<OracleDocument<T> | OracleDocument<T>[]> {
    const isArray = Array.isArray(payload);
    const values = (isArray ? payload : [payload]).map((value) => {
      const record = value as Record<string, any>;
      const now = new Date().toISOString();
      return {
        ...record,
        _id: record._id || randomBytes(12).toString('hex'),
        _inventory_type: this.entityType,
        createdAt: record.createdAt || now,
        updatedAt: now,
        __v: record.__v || 0
      };
    });

    const connection = await getConnection();
    try {
      for (const document of values) {
        await connection.execute(
          `INSERT INTO ${TABLE} (SOURCE_ID, DOCUMENT_JSON) VALUES (:sourceId, :documentJson)`,
          {
            sourceId: document._id,
            documentJson: { val: JSON.stringify(document), type: oracledb.CLOB }
          }
        );
      }
      await connection.commit();
    } catch (error) {
      await connection.rollback();
      throw error;
    } finally {
      await connection.close();
    }

    const created = values.map((value) => {
      const result: Record<string, any> = { ...value };
      delete result._inventory_type;
      return result as unknown as OracleDocument<T>;
    });
    return isArray ? created : created[0];
  }

  async findByIdAndUpdate(
    id: string,
    update: Record<string, any>,
    options: { new?: boolean } = {}
  ): Promise<OracleDocument<T> | null> {
    const connection = await getConnection();
    try {
      const result = await connection.execute(
        `SELECT SOURCE_ID, DOCUMENT_JSON FROM ${TABLE} WHERE SOURCE_ID = :sourceId FOR UPDATE`,
        { sourceId: id },
        {
          outFormat: oracledb.OUT_FORMAT_OBJECT,
          fetchInfo: { DOCUMENT_JSON: { type: oracledb.STRING } }
        }
      );
      const row = (result.rows || [])[0] as Record<string, any> | undefined;
      if (!row) {
        await connection.rollback();
        return null;
      }
      const current = documentFromRow<T>(row, this.entityType);
      if (!current) {
        await connection.rollback();
        return null;
      }
      const previous = { ...current };
      const changed = { ...current } as Record<string, any>;
      if ('$inc' in update) {
        for (const [field, amount] of Object.entries(update.$inc)) {
          changed[field] = Number(changed[field] || 0) + Number(amount);
        }
      }
      if ('$set' in update) Object.assign(changed, update.$set);
      if (!('$inc' in update) && !('$set' in update)) Object.assign(changed, update);
      changed.updatedAt = new Date().toISOString();
      changed.__v = Number(changed.__v || 0) + 1;

      await connection.execute(
        `UPDATE ${TABLE} SET DOCUMENT_JSON = :documentJson WHERE SOURCE_ID = :sourceId`,
        {
          sourceId: id,
          documentJson: {
            val: JSON.stringify({ ...changed, _inventory_type: this.entityType }),
            type: oracledb.CLOB
          }
        }
      );
      await connection.commit();
      return options.new ? (changed as OracleDocument<T>) : previous;
    } catch (error) {
      await connection.rollback();
      throw error;
    } finally {
      await connection.close();
    }
  }

  async findByIdAndDelete(id: string): Promise<OracleDocument<T> | null> {
    const connection = await getConnection();
    try {
      const result = await connection.execute(
        `SELECT SOURCE_ID, DOCUMENT_JSON FROM ${TABLE} WHERE SOURCE_ID = :sourceId FOR UPDATE`,
        { sourceId: id },
        {
          outFormat: oracledb.OUT_FORMAT_OBJECT,
          fetchInfo: { DOCUMENT_JSON: { type: oracledb.STRING } }
        }
      );
      const row = (result.rows || [])[0] as Record<string, any> | undefined;
      const document = row ? documentFromRow<T>(row, this.entityType) : null;
      if (!document) {
        await connection.rollback();
        return null;
      }
      await connection.execute(
        `DELETE FROM ${TABLE} WHERE SOURCE_ID = :sourceId`,
        { sourceId: id }
      );
      await connection.commit();
      return document;
    } catch (error) {
      await connection.rollback();
      throw error;
    } finally {
      await connection.close();
    }
  }

  async deleteMany(filter: Filter) {
    const documents = await this.find(filter);
    const connection = await getConnection();
    try {
      for (const document of documents) {
        await connection.execute(
          `DELETE FROM ${TABLE} WHERE SOURCE_ID = :sourceId`,
          { sourceId: document._id }
        );
      }
      await connection.commit();
      return { deletedCount: documents.length };
    } catch (error) {
      await connection.rollback();
      throw error;
    } finally {
      await connection.close();
    }
  }

  async aggregate(pipeline: Record<string, any>[]): Promise<Record<string, any>[]> {
    let documents: Record<string, any>[] = await this.findAllDocuments();
    for (const stage of pipeline) {
      if ('$match' in stage) {
        documents = documents.filter((document) => matches(document, stage.$match));
      } else if ('$group' in stage) {
        documents = groupDocuments(documents, stage.$group);
      } else if ('$project' in stage) {
        documents = documents.map((document) => projectDocument(document, stage.$project));
      } else if ('$sort' in stage) {
        documents = sortDocuments(documents, stage.$sort);
      } else if ('$skip' in stage) {
        documents = documents.slice(Number(stage.$skip));
      } else if ('$limit' in stage) {
        documents = documents.slice(0, Number(stage.$limit));
      } else {
        throw new Error(`Unsupported Oracle document aggregation stage: ${Object.keys(stage)[0]}`);
      }
    }
    return documents;
  }

  async populate(documents: Record<string, any>[], options: { path: string; select?: string }) {
    const relatedModel = this.relations[options.path];
    if (!relatedModel) throw new Error(`No Oracle relation configured for ${options.path}`);
    return Promise.all(documents.map(async (document) => {
      const relatedId = document[options.path];
      if (!relatedId) return document;
      const related = await relatedModel.findById(String(relatedId));
      if (!related) return document;

      const populated = { ...related } as Record<string, any>;
      for (const field of (options.select || '').split(/\s+/)) {
        if (field.startsWith('-')) delete populated[field.slice(1)];
      }
      return { ...document, [options.path]: populated };
    }));
  }
}
