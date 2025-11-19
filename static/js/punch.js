
document.addEventListener("DOMContentLoaded", () => {
  const punchBtn = document.getElementById("punch-btn");
  const punchLabel = document.getElementById("punchLabel");
  const punchNote = document.getElementById("punch-note");
  const form = document.getElementById("punch-form"); 

  /*const openCalendar = document.getElementById("calendar-icon");
  const calendarModal = document.getElementById("calendar-popup");
  const closeCalendar = document.getElementById("cal-close");
  const calBody = document.getElementById("cal-body");
  const monthLabel = document.getElementById("cal-month");
  const prevMonth = document.getElementById("cal-prev");
  const nextMonth = document.getElementById("cal-next");*/

  
  if (form) {
    form.addEventListener(
      "submit",
      () => {
        if (punchBtn) {
          punchBtn.disabled = true;
          punchBtn.textContent = "Submitting...";
        }
      },
      { once: true }
    );
  }

  
  function nowIST() {
    const d = new Date();
    const utc = d.getTime() + d.getTimezoneOffset() * 60000;
    return new Date(utc + 5.5 * 3600000);
  }

  function isSunday(d) {
    return d.getDay() === 0;
  }

  function beforeCutoff(d) {
    if (!d) d = nowIST();
    return d.getHours() < 18 || (d.getHours() === 18 && d.getMinutes() === 0 && d.getSeconds() === 0);
  }

  
  function updatePunchState() {
    if (!punchBtn) return;
    const d = nowIST();
    if (isSunday(d)) {
      punchBtn.disabled = true;
      if (punchNote) punchNote.textContent = "Sundays: attendance disabled";
    } else if (!beforeCutoff(d)) {
      punchBtn.disabled = true;
      if (punchNote) punchNote.textContent = "Time passed. Attendance closed for today.";
    } else {
      punchBtn.disabled = false;
      if (punchNote) punchNote.textContent = "Mark attendance before 6:00 PM";
    }
  }
  updatePunchState();
  setInterval(updatePunchState, 30000);

  /* 
  
  let viewDate = new Date();

  function buildWeekdaysHeader() { ... }

  async function renderCalendar(year, month) { ... }

  async function openCalendarPopup() { ... }

  function closeCalendarPopup() { ... }

  if (openCalendar) {
    console.log("calendar-icon found — attaching click listener");
    openCalendar.addEventListener("click", async () => {
      try {
        await openCalendarPopup();
      } catch (err) {
        console.error("openCalendarPopup error:", err);
        if (calendarModal) {
          const isVisible = calendarModal.style.display === "block";
          calendarModal.style.display = isVisible ? "none" : "block";
          if (isVisible) {
            calendarModal.setAttribute("aria-hidden", "true");
          } else {
            calendarModal.removeAttribute("aria-hidden");
          }
        }
      }
    });
  } else {
    console.warn("calendar-icon element not found when attaching listener");
  }

  if (closeCalendar) {
    closeCalendar.addEventListener("click", () => {
      try {
        closeCalendarPopup();
      } catch (e) {
        console.error("closeCalendarPopup error:", e);
      }
    });
  }

  if (prevMonth) {
    prevMonth.addEventListener("click", async () => {
      if (!viewDate) viewDate = new Date();
      viewDate.setMonth(viewDate.getMonth() - 1);
      await renderCalendar(viewDate.getFullYear(), viewDate.getMonth() + 1);
    });
  }

  if (nextMonth) {
    nextMonth.addEventListener("click", async () => {
      if (!viewDate) viewDate = new Date();
      viewDate.setMonth(viewDate.getMonth() + 1);
      await renderCalendar(viewDate.getFullYear(), viewDate.getMonth() + 1);
    });
  }
  */

  
  function showReminder() {
    const d = nowIST();
    if (isSunday(d)) return;
    const cut = new Date(d.getFullYear(), d.getMonth(), d.getDate(), 18, 0, 0);
    const remMs = cut - d;
    if (remMs > 0 && remMs < 4 * 3600000) {
      const t = document.createElement("div");
      t.textContent = "Reminder: please mark attendance before 6:00 PM";
      t.style.position = "fixed";
      t.style.right = "18px";
      t.style.bottom = "18px";
      t.style.background = "#fff";
      t.style.padding = "10px 12px";
      t.style.borderRadius = "8px";
      t.style.boxShadow = "0 8px 24px rgba(0,0,0,0.08)";
      document.body.appendChild(t);
      setTimeout(() => t.remove(), 8000);
    }
  }
  showReminder();
});
