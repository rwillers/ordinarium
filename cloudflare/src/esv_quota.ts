// One global rolling log, containing only timestamps. Inspect the nth most
// recent permit for each window. Each grant overwrites one slot out of 5,000.
const DAY_LIMIT = 5000;
const windows = [
  [60, 60_000],
  [1000, 3_600_000],
  [DAY_LIMIT, 86_400_000],
] as const;

export const grantEsvPreview = async (
  transaction: Pick<DurableObjectTransaction, "get" | "put">,
  now: number,
): Promise<boolean> => {
  const cursor = (await transaction.get<number>("esv:cursor")) ?? 0;
  const keys = windows.map(([limit]) => "esv:" + ((cursor + DAY_LIMIT - limit) % DAY_LIMIT));
  const timestamps = await transaction.get<number>(keys);
  for (const [index, [, duration]] of windows.entries()) {
    const timestamp = timestamps.get(keys[index]);
    if (timestamp !== undefined && now - timestamp < duration) return false;
  }
  await transaction.put({
    "esv:cursor": (cursor + 1) % DAY_LIMIT,
    ["esv:" + cursor]: now,
  });
  return true;
};
