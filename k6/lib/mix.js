// Percent of journeys. Orders are split between guests and signed-in customers. The proportions
// are our assumption: there is no real traffic data behind them.
export const MIX = { browse: 80, cart: 15, guest: 3, member: 2 };

// Journeys per 100 minutes, which keeps the percentages whole numbers: use with timeUnit "100m".
export function rateFor(name, journeysPerMinute) {
  return journeysPerMinute * MIX[name];
}

export function perSecond(name, journeysPerMinute) {
  return rateFor(name, journeysPerMinute) / 6000;
}
