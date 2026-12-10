const filters = document.querySelector("#filters");
const activities = [...document.querySelectorAll(".activity")];
const count = document.querySelector("#activity-count");

function applyFilter(category) {
  for (const button of filters.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.category === category));
  }
  for (const activity of activities) {
    activity.hidden = Boolean(category && activity.dataset.category !== category);
  }
  count.textContent = activities.filter(activity => !activity.hidden).length;
}

if (filters.children.length > 2) {
  filters.hidden = false;
  filters.addEventListener("click", event => {
    const button = event.target.closest("button");
    if (button) applyFilter(button.dataset.category);
  });

  window.addEventListener("hashchange", () => {
    if (activities.some(activity => activity.id === location.hash.slice(1) && activity.hidden)) {
      applyFilter("");
      document.getElementById(location.hash.slice(1))?.scrollIntoView();
    }
  });
}
