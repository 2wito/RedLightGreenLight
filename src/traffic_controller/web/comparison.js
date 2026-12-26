// The numbers under each intersection, and one sentence that sums them up.

const ENOUGH_VEHICLES = 30; // fewer than this says little

const byId = (id) => document.getElementById(id);

function showStats(id, { waiting, average_wait: average, passed }) {
  const values = [waiting, Math.round(average), passed];
  byId(id).querySelectorAll("dd").forEach((node, index) => {
    node.textContent = values[index];
  });
}

function verdict(smart, fixed) {
  if (Math.min(smart.passed, fixed.passed) < ENOUGH_VEHICLES) {
    return "אותם רכבים מגיעים לשני הצמתים. עוד רגע יהיו מספיק נתונים להשוואה.";
  }
  const change = Math.round((1 - smart.average_wait / fixed.average_wait) * 100);
  if (change === 0) return "כרגע ההמתנה הממוצעת זהה בשני הצמתים.";
  const word = change > 0 ? "קצרה" : "ארוכה";
  return `בצומת החכם ההמתנה הממוצעת ${word} ב־${Math.abs(change)}%.`;
}

export function showComparison({ smart_street: smart, fixed_street: fixed }) {
  showStats("smart-stats", smart);
  showStats("fixed-stats", fixed);
  byId("verdict").textContent = verdict(smart, fixed);
}
