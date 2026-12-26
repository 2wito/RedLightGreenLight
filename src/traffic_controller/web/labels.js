// Hebrew wording for the values the API returns.

export const APPROACHES = {
  north: "צפון", east: "מזרח", south: "דרום", west: "מערב",
};

export const TURNS = { through: "ישר", left: "שמאלה", right: "ימינה" };

export const LIGHTS = { red: "אדום", yellow: "צהוב", green: "ירוק" };

export const MODES = {
  smart: "מצב חכם", fixed: "זמנים קבועים", emergency: "רכב חירום",
};

// \u2060 keeps the two names on one line.
const NORTH_SOUTH = "צפון\u2060–\u2060דרום";
const EAST_WEST = "מזרח\u2060–\u2060מערב";

export const PHASES = {
  ns_through: `${NORTH_SOUTH}, ישר וימינה`,
  ns_left: `${NORTH_SOUTH}, שמאלה`,
  ew_through: `${EAST_WEST}, ישר וימינה`,
  ew_left: `${EAST_WEST}, שמאלה`,
  n_all: "כל הבאים מצפון",
  s_all: "כל הבאים מדרום",
  e_all: "כל הבאים ממזרח",
  w_all: "כל הבאים ממערב",
};

export const REASONS = {
  highest_score: "העומס הגדול ביותר",
  overdue: "המתנה ארוכה מדי",
  no_demand: "אין רכבים ממתינים",
  fixed_cycle: "לפי המחזור הקבוע",
  emergency: "רכב חירום",
};
