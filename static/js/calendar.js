document.addEventListener("DOMContentLoaded", function () {
  const calendarPopup = document.getElementById("calendar-popup");
  const monthYearLabel = document.getElementById("cal-month");
  const prevBtn = document.getElementById("cal-prev");
  const nextBtn = document.getElementById("cal-next");
  const closeBtn = document.getElementById("cal-close");
  const calendarBody = document.getElementById("cal-body");

  let currentDate = new Date();
  let attendanceDays = {};

  
  function fetchAttendanceAndRender() {
    const year = currentDate.getFullYear();
    const month = currentDate.getMonth() + 1;

    fetch(`/api/calendar/${year}/${month}`, { credentials: "same-origin" })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP error ${res.status}`);
        return res.json();
      })
      .then((data) => {
        attendanceDays = data.days || {};
        console.log(" Calendar data received:", attendanceDays);
        renderCalendar();
      })
      .catch((err) => {
        console.error(" Failed to fetch calendar data:", err);
      });
  }

  
  function renderCalendar() {
    if (!calendarBody || !monthYearLabel) return;

    calendarBody.innerHTML = "";

    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    
    monthYearLabel.textContent = currentDate.toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
    });

    
    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();

    
    const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    const weekdayRow = document.createElement("div");
    weekdayRow.className = "cal-weekdays";
    weekdays.forEach((d) => {
      const el = document.createElement("div");
      el.textContent = d;
      weekdayRow.appendChild(el);
    });
    calendarBody.appendChild(weekdayRow);

    
    const grid = document.createElement("div");
    grid.className = "cal-grid";

    
    for (let i = 0; i < firstDay; i++) {
      const empty = document.createElement("div");
      empty.className = "cal-cell empty";
      grid.appendChild(empty);
    }

    
    const presentDays = new Set();
    Object.keys(attendanceDays).forEach((key) => {
      const val = attendanceDays[key];
      if (!val) return;

      const s = String(key).trim();
      if (/^\d{1,2}$/.test(s)) {
        presentDays.add(Number(s));
      } else if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
        presentDays.add(Number(s.split("-")[2]));
      } else {
        const maybe = parseInt(s.slice(-2), 10);
        if (!isNaN(maybe)) presentDays.add(maybe);
      }
    });

    const today = new Date();

    
    for (let day = 1; day <= daysInMonth; day++) {
      const cell = document.createElement("div");
      cell.className = "cal-cell";

      const dayNum = document.createElement("div");
      dayNum.textContent = day;
      dayNum.className = "cell-day";
      cell.appendChild(dayNum);

      
      if (presentDays.has(day)) {
        const mark = document.createElement("div");
        mark.className = "att-mark";
        mark.textContent = "✓"; 
        cell.appendChild(mark);
      }

      
      if (
        today.getFullYear() === year &&
        today.getMonth() === month &&
        today.getDate() === day
      ) {
        cell.classList.add("today");
      }

      grid.appendChild(cell);
    }

    calendarBody.appendChild(grid);
  }

  
  prevBtn?.addEventListener("click", () => {
    currentDate.setMonth(currentDate.getMonth() - 1);
    fetchAttendanceAndRender();
  });
  nextBtn?.addEventListener("click", () => {
    currentDate.setMonth(currentDate.getMonth() + 1);
    fetchAttendanceAndRender();
  });
  closeBtn?.addEventListener("click", () => {
    calendarPopup.style.display = "none";
  });

  
  document.getElementById("calendar-icon")?.addEventListener("click", () => {
    calendarPopup.style.display = "block";
    fetchAttendanceAndRender();
  });
});

