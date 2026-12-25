/** "97%". Only a perfect score shows as 100%. */
export const matchPercent = (score) => `${score < 1 ? Math.min(Math.round(score * 100), 99) : 100}%`;
