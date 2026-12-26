// The banner at the top of the page, for things a person should act on.

import { APPROACHES } from "./labels.js";

function duration(seconds) {
  if (seconds < 60) return `${Math.floor(seconds)} שניות`;
  const minutes = Math.floor(seconds / 60);
  return minutes === 1 ? "דקה" : `${minutes} דקות`;
}

// One banner per problem: several stalled lanes on one side are one accident.
function summarize(alerts) {
  const banners = new Map();
  for (const { kind, seconds, approach } of alerts) {
    const key = approach ? `${kind}-${approach}` : kind;
    const longest = Math.max(seconds, banners.get(key)?.seconds ?? 0);
    banners.set(key, { key, kind, approach, seconds: longest });
  }
  return [...banners.values()];
}

function wording({ kind, approach }) {
  if (kind === "sensors_lost") {
    return {
      title: "אין נתונים מהחיישנים",
      before: "הניתוק נמשך כבר ",
      after: ". הצומת עובד בזמנים קבועים עד שהחיבור יחזור.",
    };
  }
  return {
    title: `חשד לתאונה: הבאים מ${APPROACHES[approach]} לא זזים`,
    before: "אין תנועה כבר ",
    after: ", למרות אור ירוק. בדקו את המקום. ייתכן גם שחיישן נתקע.",
  };
}

function createBanner(banner) {
  const { title, before, after } = wording(banner);
  const node = document.createElement("div");
  node.className = "banner";
  node.dataset.kind = banner.kind;
  const heading = document.createElement("strong");
  heading.textContent = title;
  const text = document.createElement("p");
  const time = document.createElement("span");
  time.dataset.key = banner.key;
  text.append(before, time, after);
  node.append(heading, text);
  return node;
}

export function createAlerts(container) {
  let shown = "";
  return (alerts) => {
    const banners = summarize(alerts);
    const keys = banners.map((banner) => banner.key).join();
    // Rebuilt only when the problems change, so screen readers say it once.
    if (keys !== shown) {
      container.replaceChildren(...banners.map(createBanner));
      shown = keys;
    }
    const times = container.querySelectorAll("[data-key]");
    banners.forEach((banner, index) => {
      times[index].textContent = duration(banner.seconds);
    });
  };
}
