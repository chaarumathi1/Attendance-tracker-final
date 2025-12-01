

document.addEventListener("DOMContentLoaded", function () {
  const calendarIcon = document.getElementById("calendar-icon");
  const calendarPopup = document.getElementById("calendar-popup");
  const calClose = document.getElementById("cal-close");
  const calendarContainer = document.getElementById("cal-body");
  const monthYearLabel = document.getElementById("cal-month");
  const prevBtn = document.getElementById("cal-prev");
  const nextBtn = document.getElementById("cal-next");
  const chartCanvas = document.getElementById("attendanceChart");

  let currentDate = new Date();
  let attendanceDates = [];

  // --- Calendar toggle ---
  if (calendarIcon && calendarPopup) {
  calendarIcon.addEventListener("click", (e) => {
    e.stopPropagation();

    const isVisible = calendarPopup.classList.toggle("show");
    calendarPopup.setAttribute("aria-hidden", !isVisible);

    if (isVisible) fetchAttendanceAndRender();
  });
}


  if (calClose) calClose.addEventListener("click", (e) => {
  e.stopPropagation();
  calendarPopup.classList.remove("show");
  calendarPopup.setAttribute("aria-hidden", "true");
});


  document.addEventListener("click", (e) => {
  if (
    calendarPopup.classList.contains("show") &&
    !calendarPopup.contains(e.target) &&
    !calendarIcon.contains(e.target)
  ) {
    calendarPopup.classList.remove("show");
    calendarPopup.setAttribute("aria-hidden", "true");
  }
});


  // --- Fetch attendance and render ---
  function fetchAttendanceAndRender() {
    fetch("/api/my_attendance")
      .then((res) => res.json())
      .then((data) => {
        console.log("Attendance API response:", data);
        attendanceDates = Object.keys(data.days || {});
        renderCalendar();
        renderChart(attendanceDates.length); // only present days
      })
      .catch((err) => {
        console.error("Failed to fetch attendance:", err);
        attendanceDates = [];
        renderCalendar();
        renderChart(0); // zero present
      });
  }

  // --- Render Calendar ---
  function renderCalendar() {
    if (!calendarContainer || !monthYearLabel) return;

    calendarContainer.innerHTML = "";
    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    monthYearLabel.textContent = currentDate.toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
    });

    // Weekdays
    const weekdays = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
    const weekdaysEl = document.createElement("div");
    weekdaysEl.className = "cal-weekdays";
    weekdays.forEach((w) => {
      const d = document.createElement("div");
      d.textContent = w;
      weekdaysEl.appendChild(d);
    });
    calendarContainer.appendChild(weekdaysEl);

    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const grid = document.createElement("div");
    grid.className = "cal-grid";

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

      const dateStr = `${year}-${String(month + 1).padStart(2,"0")}-${String(day).padStart(2,"0")}`;

      const dayNum = document.createElement("div");
      dayNum.textContent = day;
      dayNum.style.fontWeight = "600";
      cell.appendChild(dayNum);

      // ✅ Add tick only if present
      if (attendanceDates.includes(dateStr)) {
        const mark = document.createElement("span");
        mark.className = "att-mark";
        mark.textContent = "✔";
        mark.style.color = "green";
        mark.style.fontWeight = "bold";
        mark.style.fontSize = "14px";
        mark.style.marginTop = "4px";
        cell.appendChild(mark);
        cell.classList.add("present");
      }

      if (today.getFullYear() === year && today.getMonth() === month && today.getDate() === day) {
        cell.classList.add("today");
      }

      grid.appendChild(cell);
    }

    // Trailing empty cells
    const rem = grid.children.length % 7;
    if (rem !== 0) {
      for (let i = 0; i < 7 - rem; i++) {
        const empty = document.createElement("div");
        empty.className = "cal-cell empty";
        grid.appendChild(empty);
      }
    }

    calendarContainer.appendChild(grid);
  }

  // --- Prev/Next Month ---
  prevBtn && prevBtn.addEventListener("click", () => {
    currentDate.setMonth(currentDate.getMonth() - 1);
    renderCalendar();
  });
  nextBtn && nextBtn.addEventListener("click", () => {
    currentDate.setMonth(currentDate.getMonth() + 1);
    renderCalendar();
  });

  // --- Doughnut Chart (only present days) ---
  function renderChart(present) {
    if (!chartCanvas || typeof Chart === "undefined") return;

    const ctx = chartCanvas.getContext("2d");

    if (chartCanvas._chartInstance) chartCanvas._chartInstance.destroy();

    chartCanvas._chartInstance = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: ["Present"], // only present
        datasets: [{
          data: [present],    // only present count
          backgroundColor: ["#198754"], // green
          borderWidth: 2,
          borderColor: "#fff",
          hoverOffset: 10
        }]
      },
      options: {
        cutout: "70%",
        plugins: {
          legend: { position: "bottom", labels: { color: "#333", font: { size: 14 } } },
          tooltip: { 
            backgroundColor: "#0d6efd", 
            titleColor: "#fff", 
            bodyColor: "#fff", 
            padding: 10, 
            cornerRadius: 6 
          }
        },
        animation: { animateScale: true, animateRotate: true, duration: 1200 }
      }
    });
  }

  // Initial fetch + render
  fetchAttendanceAndRender();
});


