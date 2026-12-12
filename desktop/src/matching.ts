// Text agreement only. Never infer identity from missing values or similar names.
export function normalized(value: string): string {
  return value.normalize('NFKC').trim().replace(/\s+/gu, ' ').toLowerCase();
}
export function fieldsAgree(left: string, right: string): boolean {
  const a = normalized(left);
  return a.length > 0 && a === normalized(right);
}
