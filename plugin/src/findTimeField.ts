interface NamedField {
  name: string;
}

export function findTimeField<T extends NamedField>(fields: readonly T[]): T | undefined {
  const timeField = fields.find((field) => field.name.toLowerCase() === 'time');
  return timeField ?? fields.find((field) => field.name.toLowerCase() === 'bucket_utc');
}
