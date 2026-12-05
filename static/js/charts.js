function initDashboardCharts(analytics) {
  if (typeof Chart === "undefined" || !analytics) return;

  Chart.defaults.font.family = '"Inter", "Segoe UI", system-ui, sans-serif';
  Chart.defaults.color = "#475569";

  // 1. Survival Rate Trend Chart (Line)
  const trendEl = document.getElementById("survivalTrendChart");
  if (trendEl) {
    const trends = analytics.historical_trends || [];
    new Chart(trendEl, {
      type: "line",
      data: {
        labels: trends.map((t) => t.label),
        datasets: [
          {
            label: "Survival Rate (%)",
            data: trends.map((t) => t.survival_rate),
            borderColor: "#15803d",
            backgroundColor: "rgba(34, 197, 94, 0.16)",
            fill: true,
            tension: 0.35,
            pointRadius: 4,
            pointBackgroundColor: "#14532d",
          },
          {
            label: "Inspection Coverage (%)",
            data: trends.map((t) => t.inspection_coverage),
            borderColor: "#0284c7",
            backgroundColor: "rgba(2, 132, 199, 0.08)",
            borderDash: [5, 4],
            fill: false,
            tension: 0.3,
            pointRadius: 3,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { beginAtZero: true, max: 100, ticks: { callback: (v) => v + "%" } },
        },
        plugins: { legend: { position: "bottom" } },
      },
    });
  }

  // 2. Health Status Pie / Doughnut Chart
  const pieEl = document.getElementById("healthPieChart");
  if (pieEl) {
    const ov = analytics.overall || {};
    new Chart(pieEl, {
      type: "doughnut",
      data: {
        labels: ["Alive", "Needs Attention", "Dead", "Uninspected (Pending)"],
        datasets: [
          {
            data: [
              ov.alive || 0,
              ov.needs_attention || 0,
              ov.dead || 0,
              ov.uninspected || 0,
            ],
            backgroundColor: ["#16a34a", "#f59e0b", "#dc2626", "#94a3b8"],
            borderWidth: 2,
            borderColor: "#ffffff",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "60%",
        plugins: { legend: { position: "bottom" } },
      },
    });
  }

  // 3. Monthly Plantation Graph (Bar)
  const monthlyEl = document.getElementById("monthlyPlantationChart");
  if (monthlyEl) {
    const monthly = analytics.monthly_plantation || [];
    new Chart(monthlyEl, {
      type: "bar",
      data: {
        labels: monthly.map((m) => m.label),
        datasets: [
          {
            label: "Saplings Planted",
            data: monthly.map((m) => m.planted),
            backgroundColor: "#22c55e",
            borderRadius: 8,
            maxBarThickness: 46,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
        plugins: { legend: { display: false } },
      },
    });
  }

  // 4. Species-Wise Survival Chart
  const speciesEl = document.getElementById("speciesSurvivalChart");
  if (speciesEl) {
    const species = analytics.species_stats || [];
    new Chart(speciesEl, {
      type: "bar",
      data: {
        labels: species.map((s) => s.species_name.split(" (")[0]),
        datasets: [
          {
            label: "Survival Rate (%)",
            data: species.map((s) => s.survival_rate),
            backgroundColor: "#15803d",
            borderRadius: 6,
          },
          {
            label: "Inspection Coverage (%)",
            data: species.map((s) => s.inspection_coverage),
            backgroundColor: "#7dd3fc",
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { beginAtZero: true, max: 100, ticks: { callback: (v) => v + "%" } },
        },
        plugins: { legend: { position: "bottom" } },
      },
    });
  }

  // 5. Zone-Wise Survival Chart
  const zoneEl = document.getElementById("zoneSurvivalChart");
  if (zoneEl) {
    const zones = analytics.zone_stats || [];
    new Chart(zoneEl, {
      type: "bar",
      data: {
        labels: zones.map((z) => z.zone_name),
        datasets: [
          { label: "Alive", data: zones.map((z) => z.alive), backgroundColor: "#16a34a" },
          { label: "Needs Attention", data: zones.map((z) => z.needs_attention), backgroundColor: "#f59e0b" },
          { label: "Dead", data: zones.map((z) => z.dead), backgroundColor: "#dc2626" },
          { label: "Uninspected", data: zones.map((z) => z.uninspected), backgroundColor: "#94a3b8" },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { stacked: true },
          y: { stacked: true, beginAtZero: true, ticks: { precision: 0 } },
        },
        plugins: { legend: { position: "bottom" } },
      },
    });
  }

  // 6. Inspection Progress Chart (7 / 30 / 60 / 90 Days)
  const progressEl = document.getElementById("inspectionProgressChart");
  if (progressEl) {
    const milestones = analytics.milestone_progress || [];
    new Chart(progressEl, {
      type: "bar",
      data: {
        labels: milestones.map((m) => m.label),
        datasets: [
          {
            label: "Completed",
            data: milestones.map((m) => m.completed),
            backgroundColor: "#16a34a",
            borderRadius: 6,
          },
          {
            label: "Due Now",
            data: milestones.map((m) => m.due_now),
            backgroundColor: "#0284c7",
            borderRadius: 6,
          },
          {
            label: "Overdue",
            data: milestones.map((m) => m.overdue),
            backgroundColor: "#dc2626",
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
        plugins: { legend: { position: "bottom" } },
      },
    });
  }
}
