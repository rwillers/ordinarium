export type RateLimitCounter = {
  count: number;
  last_denied_at?: number;
  window_started_at: number;
};

export type RateLimitOutcome = {
  success: boolean;
  retry_after_seconds: number;
  remaining: number;
};

export const consumeRateLimit = (
  stored: RateLimitCounter | undefined,
  now: number,
  limit: number,
  windowMs = 60_000,
): { counter: RateLimitCounter; outcome: RateLimitOutcome } => {
  const counter =
    stored && now - stored.window_started_at < windowMs
      ? { ...stored }
      : { count: 0, window_started_at: now };
  if (stored?.last_denied_at !== undefined) {
    counter.last_denied_at = stored.last_denied_at;
  }
  if (counter.count >= limit) {
    // Only the first rejection per window writes state, even under a flood.
    if ((counter.last_denied_at ?? -1) < counter.window_started_at) {
      counter.last_denied_at = now;
    }
    return {
      counter,
      outcome: {
        success: false,
        retry_after_seconds: Math.max(
          1,
          Math.ceil((counter.window_started_at + windowMs - now) / 1000),
        ),
        remaining: 0,
      },
    };
  }
  counter.count += 1;
  return {
    counter,
    outcome: {
      success: true,
      retry_after_seconds: 0,
      remaining: Math.max(0, limit - counter.count),
    },
  };
};

// Detect repeat throttling across windows without logging a client identifier.
export const repeatedLimit = (
  stored: RateLimitCounter | undefined,
  counter: RateLimitCounter,
): boolean =>
  stored?.last_denied_at !== undefined &&
  counter.last_denied_at !== undefined &&
  counter.last_denied_at !== stored.last_denied_at &&
  counter.last_denied_at - stored.last_denied_at <= 5 * 60_000;
