
document.addEventListener("DOMContentLoaded", function () {
  
  const calendarIcon = document.getElementById("calendar-icon");
  const calendarPopup = document.getElementById("calendar-popup");
  const calClose = document.getElementById("cal-close");

  if (calendarIcon && calendarPopup) {
    calendarIcon.addEventListener("click", (e) => {
      e.stopPropagation();
      calendarPopup.style.display =
        calendarPopup.style.display === "block" ? "none" : "block";
    });
  }
  if (calClose) calClose.addEventListener("click", () => (calendarPopup.style.display = "none"));

  
  document.addEventListener("click", (e) => {
    if (calendarPopup && !calendarPopup.contains(e.target) && !calendarIcon.contains(e.target)) {
      calendarPopup.style.display = "none";
    }
  });

  
  const calendarContainer = document.getElementById("cal-body");
  const monthYearLabel = document.getElementById("cal-month");
  const prevBtn = document.getElementById("cal-prev");
  const nextBtn = document.getElementById("cal-next");

  let currentDate = new Date();
  let attendanceDates = [];

  function fetchAttendanceAndRender() {
    fetch("/api/my_attendance")
      .then((r) => r.json())
      .then((data) => {
        attendanceDates = data.dates || [];
        renderCalendar();
      })
      .catch((err) => {
        console.error("Failed to load /api/my_attendance:", err);
        attendanceDates = [];
        renderCalendar();
      });
  }

  function renderCalendar() {
    if (!calendarContainer || !monthYearLabel) return;

    calendarContainer.innerHTML = "";

    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    monthYearLabel.textContent = currentDate.toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
    });

   
    const weekdays = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
    const weekdaysEl = document.createElement("div");
    weekdaysEl.className = "cal-weekdays";
    weekdays.forEach(w => {
      const d = document.createElement("div");
      d.textContent = w;
      weekdaysEl.appendChild(d);
    });
    calendarContainer.appendChild(weekdaysEl);

    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();

    const grid = document.createElement("div");
    grid.className = "cal-grid";

    
    for (let i = 0; i < firstDay; i++) {
      const empty = document.createElement("div");
      empty.className = "cal-cell empty";
      grid.appendChild(empty);
    }

    
    for (let day = 1; day <= daysInMonth; day++) {
      const cell = document.createElement("div");
      cell.className = "cal-cell";
      const dateStr = `${year}-${String(month + 1).padStart(2,"0")}-${String(day).padStart(2,"0")}`;

      const dayNum = document.createElement("div");
      dayNum.textContent = day;
      dayNum.style.fontWeight = "600";
      cell.appendChild(dayNum);

      if (attendanceDates.includes(dateStr)) {
        const mark = document.createElement("span");
        mark.className = "att-mark";
        mark.textContent = "Present";
        cell.appendChild(mark);
      }

      
      const today = new Date();
      if (today.getFullYear() === year && today.getMonth() === month && today.getDate() === day) {
        cell.classList.add("today");
      }

      grid.appendChild(cell);
    }

    calendarContainer.appendChild(grid);
  }

  prevBtn && prevBtn.addEventListener("click", () => {
    currentDate.setMonth(currentDate.getMonth() - 1);
    renderCalendar();
  });
  nextBtn && nextBtn.addEventListener("click", () => {
    currentDate.setMonth(currentDate.getMonth() + 1);
    renderCalendar();
  });

  
  fetchAttendanceAndRender();

  
  try {
    const chartCanvas = document.getElementById("attendanceChart");
    if (chartCanvas && typeof Chart !== "undefined") {
      const present = parseInt(chartCanvas.dataset.present || "0", 10);
      const absent = parseInt(chartCanvas.dataset.absent || "0", 10);

      const ctx = chartCanvas.getContext("2d");
      
      if (chartCanvas._chartInstance) chartCanvas._chartInstance.destroy();

      chartCanvas._chartInstance = new Chart(ctx, {
        type: "doughnut",
        data: {
          labels: ["Present"],
          datasets: [{
            data: [present],
            backgroundColor: ["#198754"],
            borderWidth: 2,
            borderColor: "#fff",
            hoverOffset: 10
          }]
        },
        options: {
          cutout: "70%",
          plugins: {
            legend: { position: "bottom", labels: { color: "#333", font: { size: 14 } } },
            tooltip: { backgroundColor: "#0d6efd", titleColor: "#fff", bodyColor: "#fff", padding: 10, cornerRadius: 6 }
          },
          animation: { animateScale: true, animateRotate: true, duration: 1200 }
        }
      });
    } else if (!chartCanvas) {
      console.warn("#attendanceChart not found in DOM.");
    } else {
      console.warn("Chart.js not loaded. Make sure <script src='https://cdn.jsdelivr.net/npm/chart.js'></script> is included before this file.");
    }
  } catch (e) {
    console.error("Error initializing chart:", e);
  }
});

