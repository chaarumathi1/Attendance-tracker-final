document.addEventListener("DOMContentLoaded", () => {
  // DOM elements
  const calendarIcon = document.getElementById("calendar-icon");
  const calendarPopup = document.getElementById("calendar-popup");
  const calClose = document.getElementById("cal-close");
  const monthYearLabel = document.getElementById("cal-month");
  const prevBtn = document.getElementById("cal-prev");
  const nextBtn = document.getElementById("cal-next");
  const calendarBody = document.getElementById("cal-body");

  if (!calendarPopup || !calendarBody || !monthYearLabel) {
    console.warn("Calendar DOM missing. Check IDs.");
    return;
  }

  let currentDate = new Date();
  let attendanceSet = new Set();

  // Utility: format date as YYYY-MM-DD
  function ymd(d) {
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  // Fetch attendance for current month view
  async function fetchAttendanceForView() {
    const y = currentDate.getFullYear();
    const m = currentDate.getMonth() + 1;
    attendanceSet = new Set();

    // Try monthly endpoint
    try {
      const res = await fetch(`/api/calendar/${y}/${m}`, { credentials: "same-origin" });
      if (res.ok) {
        const json = await res.json();
        const daysObj = json.days || {};
        for (const k of Object.keys(daysObj)) {
          if (!daysObj[k]) continue;
          if (/^\d{1,2}$/.test(k)) {
            attendanceSet.add(ymd(new Date(y, m - 1, Number(k))));
          } else if (/^\d{4}-\d{2}-\d{2}$/.test(k)) {
            attendanceSet.add(k);
          } else {
            const n = parseInt(String(k).slice(-2), 10);
            if (!isNaN(n)) attendanceSet.add(ymd(new Date(y, m - 1, n)));
          }
        }
        return;
      }
    } catch (err) {
      console.warn("Monthly endpoint failed:", err);
    }

    // Fallback: /api/my_attendance
    try {
      const res2 = await fetch("/api/my_attendance", { credentials: "same-origin" });
      if (res2.ok) {
        const json2 = await res2.json();
        const arr = json2.dates || json2 || [];
        for (const s of arr) {
          if (!s) continue;
          if (/^\d{4}-\d{2}-\d{2}$/.test(s)) attendanceSet.add(s);
          else if (/^\d{1,2}$/.test(String(s))) {
            attendanceSet.add(ymd(new Date(y, m - 1, Number(s))));
          } else {
            const parsed = new Date(s);
            if (!isNaN(parsed)) attendanceSet.add(ymd(parsed));
          }
        }
      }
    } catch (err) {
      console.error("Fallback attendance fetch failed:", err);
    }
  }
/*
  // Render calendar UI
  function renderCalendar() {
    calendarBody.innerHTML = "";

    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    monthYearLabel.textContent = currentDate.toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
    });

    // Weekday headers
    const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    const weekdaysRow = document.createElement("div");
    weekdaysRow.className = "cal-weekdays";
    weekdays.forEach((w) => {
      const el = document.createElement("div");
      el.textContent = w;
      weekdaysRow.appendChild(el);
    });
    calendarBody.appendChild(weekdaysRow);

    const grid = document.createElement("div");
    grid.className = "cal-grid";

    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();

    // Leading empty cells
    for (let i = 0; i < firstDay; i++) {
      const empty = document.createElement("div");
      empty.className = "cal-cell empty";
      grid.appendChild(empty);
    }

    const today = new Date();

    for (let day = 1; day <= daysInMonth; day++) {
      const cell = document.createElement("div");
      cell.className = "cal-cell";

      const num = document.createElement("div");
      num.className = "cell-day";
      num.textContent = day;
      cell.appendChild(num);

      const dtYmd = `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
      if (attendanceSet.has(dtYmd)) {
        const tick = document.createElement("div");
        tick.className = "att-mark";
        tick.textContent = "✓";
        cell.appendChild(tick);
        cell.classList.add("present");
      }

      if (today.getFullYear() === year && today.getMonth() === month && today.getDate() === day) {
        cell.classList.add("today");
      }

      grid.appendChild(cell);
    }

    // Trailing blanks to complete last week
    const rem = grid.children.length % 7;
    if (rem !== 0) {
      for (let i = 0; i < 7 - rem; i++) {
        const e = document.createElement("div");
        e.className = "cal-cell empty";
        grid.appendChild(e);
      }
    }

    calendarBody.appendChild(grid);
  }
*/
  // Navigation
  async function gotoPrev() {
    currentDate.setMonth(currentDate.getMonth() - 1);
    await fetchAttendanceForView();
    renderCalendar();
  }

  async function gotoNext() {
    currentDate.setMonth(currentDate.getMonth() + 1);
    await fetchAttendanceForView();
    renderCalendar();
  }

  // --------------------------
  // Popup handling (old working logic)
  // --------------------------
  let justOpened = false;

  calendarPopup.addEventListener("click", (e) => e.stopPropagation());

  calendarIcon?.addEventListener("click", (e) => {
    e.stopPropagation();
    justOpened = true;

    const isOpen = calendarPopup.style.display === "block";
    calendarPopup.style.display = isOpen ? "none" : "block";

    // if (!isOpen) fetchAttendanceForView().then(renderCalendar);

    setTimeout(() => {
      justOpened = false;
    }, 120);
  });

  document.addEventListener("click", (e) => {
    if (justOpened) return;
    if (calendarPopup.style.display === "block" && !calendarPopup.contains(e.target)) {
      calendarPopup.style.display = "none";
    }
  });

  calClose?.addEventListener("click", () => {
    calendarPopup.style.display = "none";
  });

  prevBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    gotoPrev();
  });
  nextBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    gotoNext();
  });

  // Initial load if popup visible by default
  /*
  if (calendarPopup.style.display === "block") {
    fetchAttendanceForView().then(renderCalendar);
  } */
});

