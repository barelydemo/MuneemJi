// snake_case (API JSON) <-> camelCase (TypeScript). Keys only; values are left as they are.

const toCamel = (key: string) => key.replace(/_([a-z0-9])/g, (_, c: string) => c.toUpperCase());
const toSnake = (key: string) => key.replace(/[A-Z]/g, (c) => `_${c.toLowerCase()}`);

function convertKeys(value: unknown, convert: (key: string) => string): unknown {
  if (Array.isArray(value)) return value.map((v) => convertKeys(v, convert));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([k, v]) => [convert(k), convertKeys(v, convert)]),
    );
  }
  return value;
}

export function keysToCamel<T>(value: unknown): T {
  return convertKeys(value, toCamel) as T;
}

export function keysToSnake<T>(value: unknown): T {
  return convertKeys(value, toSnake) as T;
}
