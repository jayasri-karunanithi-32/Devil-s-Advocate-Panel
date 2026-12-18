/**
 * Format INR currency values cleanly and convert USD figures only when a
 * reliable live exchange rate is available. Never invents a fallback rate.
 */

const UNIT_MULTIPLIERS: Record<string, number> = {
  k: 1_000,
  thousand: 1_000,
  m: 1_000_000,
  mn: 1_000_000,
  million: 1_000_000,
  b: 1_000_000_000,
  bn: 1_000_000_000,
  billion: 1_000_000_000,
};

export function formatInrAmount(amountInInr: number): string {
  if (!Number.isFinite(amountInInr) || amountInInr < 0) return "₹0";
  if (amountInInr >= 10_000_000) {
    return `₹${(amountInInr / 10_000_000).toFixed(2)} Cr`;
  }
  if (amountInInr >= 100_000) {
    return `₹${(amountInInr / 100_000).toFixed(2)} L`;
  }
  return `₹${Math.round(amountInInr).toLocaleString("en-IN")}`;
}

/**
 * Replace USD expressions (e.g., "$2.0M", "USD 500,000", "$2,500") with INR
 * when `usdToInrRate` is available. If `usdToInrRate` is null/unavailable,
 * returns the original text untouched.
 */
export function convertUsdTextToInr(
  text: string,
  usdToInrRate: number | null
): string {
  if (!text || usdToInrRate === null || usdToInrRate <= 0) {
    return text;
  }

  const usdPattern =
    /(?:USD\s*|\$)\s*(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|m|mn|million|b|bn|billion)?\b/gi;

  return text.replace(usdPattern, (_match, rawNum: string, rawUnit?: string) => {
    const numeric = Number(rawNum.replace(/,/g, ""));
    if (!Number.isFinite(numeric)) return _match;
    const multiplier = rawUnit ? UNIT_MULTIPLIERS[rawUnit.toLowerCase()] ?? 1 : 1;
    const inrValue = numeric * multiplier * usdToInrRate;
    return formatInrAmount(inrValue);
  });
}
