/* ===== NDS Forex Signal Provider - Main Application JS ===== */

let chart = null;
let candleSeries = null;
let volumeSeries = null;
let currentPair = "EUR/USD";
let currentTimeframe = "H1";
let analysisData = null;
let overlayMarkers = [];
let overlayVisible = { ob: true, fvg: true, sd: true, sweep: true };
let refreshInterval = null;

// Zone line series references
let zoneLines = [];
let priceLines = [];

// ===== Initialization =====
document.addEventListener("DOMContentLoaded", () => {
    initChart();
    loadData();
    startAutoRefresh();
    updateClock();
    setInterval(updateClock, 1000);

    document.getElementById("pairSearch").addEventListener("input", filterPairs);
});

function initChart() {
    const container = document.getElementById("chart");
    chart = LightweightCharts.createChart(container, {
        layout: {
            background: { type: "solid", color: "#0a0e17" },
            textColor: "#94a3b8",
            fontSize: 12,
        },
        grid: {
            vertLines: { color: "rgba(30,58,95,0.3)" },
            horzLines: { color: "rgba(30,58,95,0.3)" },
        },
        crosshair: {
            mode: LightweightCharts.CrosshairMode.Normal,
            vertLine: { color: "rgba(59,130,246,0.4)", style: 0, width: 1 },
            horzLine: { color: "rgba(59,130,246,0.4)", style: 0, width: 1 },
        },
        rightPriceScale: {
            borderColor: "#1e3a5f",
            scaleMargins: { top: 0.1, bottom: 0.2 },
        },
        timeScale: {
            borderColor: "#1e3a5f",
            timeVisible: true,
            secondsVisible: false,
        },
        handleScroll: { vertTouchDrag: false },
    });

    candleSeries = chart.addCandlestickSeries({
        upColor: "#22c55e",
        downColor: "#ef4444",
        borderUpColor: "#22c55e",
        borderDownColor: "#ef4444",
        wickUpColor: "#22c55e",
        wickDownColor: "#ef4444",
    });

    volumeSeries = chart.addHistogramSeries({
        priceFormat: { type: "volume" },
        priceScaleId: "",
        scaleMargins: { top: 0.85, bottom: 0 },
    });

    // Auto resize
    const resizeObserver = new ResizeObserver(() => {
        chart.applyOptions({
            width: container.clientWidth,
            height: container.clientHeight,
        });
    });
    resizeObserver.observe(container);
}

// ===== Data Loading =====
async function loadData() {
    try {
        const [candlesRes, analysisRes, pricesRes, scannerRes] = await Promise.all([
            fetch(`/api/candles?pair=${encodeURIComponent(currentPair)}&timeframe=${currentTimeframe}`),
            fetch(`/api/analysis?pair=${encodeURIComponent(currentPair)}&timeframe=${currentTimeframe}`),
            fetch("/api/prices"),
            fetch(`/api/signals/all?timeframe=${currentTimeframe}`),
        ]);

        const candlesData = await candlesRes.json();
        const analysisResult = await analysisRes.json();
        const pricesData = await pricesRes.json();
        const scannerData = await scannerRes.json();

        analysisData = analysisResult.analysis;

        updateChart(candlesData.candles);
        updateSignalPanel(analysisData.signal);
        updateAnalysisReasons(analysisData.signal.reasons);
        updateComponentCounts(analysisData);
        updatePrices(pricesData.prices);
        updateScanner(scannerData.signals);
        drawOverlays();
    } catch (err) {
        console.error("Error loading data:", err);
    }
}

function updateChart(candles) {
    candleSeries.setData(candles);

    const volumeData = candles.map((c) => ({
        time: c.time,
        value: c.volume,
        color: c.close >= c.open ? "rgba(34,197,94,0.3)" : "rgba(239,68,68,0.3)",
    }));
    volumeSeries.setData(volumeData);

    chart.timeScale().fitContent();
}

// ===== Overlays =====
function drawOverlays() {
    if (!analysisData) return;

    // Remove old zone lines
    zoneLines.forEach((line) => {
        try { chart.removeSeries(line); } catch (_) { /* ignore */ }
    });
    zoneLines = [];

    // Remove old price lines
    priceLines.forEach((line) => {
        try { candleSeries.removePriceLine(line); } catch (_) { /* ignore */ }
    });
    priceLines = [];

    const markers = [];

    // Supply/Demand Zones
    if (overlayVisible.sd && analysisData.supply_demand_zones) {
        analysisData.supply_demand_zones.forEach((zone) => {
            if (!zone.time) return;
            const color = zone.type === "demand" ? "rgba(34,197,94,0.12)" : "rgba(239,68,68,0.12)";
            const borderColor = zone.type === "demand" ? "#22c55e" : "#ef4444";

            // Add a price line for the zone
            const topLine = candleSeries.createPriceLine({
                price: zone.top,
                color: borderColor,
                lineWidth: 1,
                lineStyle: LightweightCharts.LineStyle.Dashed,
                axisLabelVisible: false,
            });
            priceLines.push(topLine);
            const bottomLine = candleSeries.createPriceLine({
                price: zone.bottom,
                color: borderColor,
                lineWidth: 1,
                lineStyle: LightweightCharts.LineStyle.Dashed,
                axisLabelVisible: false,
            });
            priceLines.push(bottomLine);
        });
    }

    // Order Blocks
    if (overlayVisible.ob && analysisData.order_blocks) {
        analysisData.order_blocks.forEach((ob) => {
            if (!ob.time) return;
            const isBullish = ob.type === "bullish_ob";
            markers.push({
                time: ob.time,
                position: isBullish ? "belowBar" : "aboveBar",
                shape: "square",
                color: isBullish ? "#22c55e" : "#ef4444",
                text: isBullish ? "OB↑" : "OB↓",
            });
        });
    }

    // Fair Value Gaps
    if (overlayVisible.fvg && analysisData.fair_value_gaps) {
        analysisData.fair_value_gaps.forEach((fvg) => {
            if (!fvg.time) return;
            const isBullish = fvg.type === "bullish_fvg";
            markers.push({
                time: fvg.time,
                position: isBullish ? "belowBar" : "aboveBar",
                shape: "arrowUp",
                color: isBullish ? "#06b6d4" : "#a855f7",
                text: "FVG",
            });
        });
    }

    // Liquidity Sweeps
    if (overlayVisible.sweep && analysisData.liquidity_sweeps) {
        analysisData.liquidity_sweeps.forEach((sweep) => {
            if (!sweep.time) return;
            const isBullish = sweep.type === "bullish_sweep";
            markers.push({
                time: sweep.time,
                position: isBullish ? "belowBar" : "aboveBar",
                shape: "circle",
                color: "#eab308",
                text: isBullish ? "SWP↑" : "SWP↓",
            });
        });
    }

    // Market Structure events
    if (analysisData.market_structure) {
        analysisData.market_structure.forEach((event) => {
            if (!event) return;
            // These don't have time stamps from the API directly, so skip for now
        });
    }

    // Sort markers by time (required by lightweight-charts)
    markers.sort((a, b) => a.time - b.time);

    // Deduplicate markers at the same time
    const seen = new Set();
    const uniqueMarkers = markers.filter((m) => {
        const key = `${m.time}-${m.text}`;
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
    });

    candleSeries.setMarkers(uniqueMarkers);
}

// ===== Signal Panel =====
function updateSignalPanel(signal) {
    const badge = document.getElementById("signalBadge");
    badge.textContent = signal.signal;
    badge.className = "signal-badge";

    if (signal.signal.includes("BUY")) badge.classList.add("buy");
    else if (signal.signal.includes("SELL")) badge.classList.add("sell");
    else badge.classList.add("neutral");

    document.getElementById("signalScore").textContent = signal.score;
    document.getElementById("signalEntry").textContent = signal.entry || "--";
    document.getElementById("signalSL").textContent = signal.stop_loss || "--";
    document.getElementById("signalTP").textContent = signal.take_profit || "--";
    document.getElementById("signalRR").textContent = signal.risk_reward || "--";

    const trend = document.getElementById("signalTrend");
    trend.textContent = signal.trend ? signal.trend.toUpperCase() : "--";
    trend.style.color = signal.trend === "bullish" ? "#22c55e" : signal.trend === "bearish" ? "#ef4444" : "#eab308";
}

function updateAnalysisReasons(reasons) {
    const list = document.getElementById("reasonsList");
    if (!reasons || reasons.length === 0) {
        list.innerHTML = '<li>No significant signals detected</li>';
        return;
    }

    list.innerHTML = reasons.map((r) => {
        let cls = "";
        if (r.toLowerCase().includes("bullish") || r.toLowerCase().includes("demand") || r.toLowerCase().includes("buy")) cls = "bullish";
        if (r.toLowerCase().includes("bearish") || r.toLowerCase().includes("supply") || r.toLowerCase().includes("sell")) cls = "bearish";
        return `<li class="${cls}">${r}</li>`;
    }).join("");
}

function updateComponentCounts(data) {
    document.getElementById("countOB").textContent = (data.order_blocks || []).length;
    document.getElementById("countFVG").textContent = (data.fair_value_gaps || []).length;
    document.getElementById("countSD").textContent = (data.supply_demand_zones || []).length;
    document.getElementById("countSweep").textContent = (data.liquidity_sweeps || []).length;
    document.getElementById("countStructure").textContent = (data.market_structure || []).length;
}

// ===== Prices =====
function updatePrices(prices) {
    prices.forEach((p) => {
        const key = p.pair.replace("/", "-");
        const priceEl = document.getElementById(`price-${key}`);
        const spreadEl = document.getElementById(`spread-${key}`);
        if (priceEl) {
            const oldPrice = parseFloat(priceEl.dataset.price || 0);
            priceEl.textContent = p.bid;
            priceEl.dataset.price = p.bid;
            if (oldPrice && p.bid > oldPrice) priceEl.style.color = "#22c55e";
            else if (oldPrice && p.bid < oldPrice) priceEl.style.color = "#ef4444";
            else priceEl.style.color = "#e2e8f0";
        }
        if (spreadEl) spreadEl.textContent = `${p.spread} pips`;
    });
}

// ===== Scanner =====
function updateScanner(signals) {
    const list = document.getElementById("scannerList");
    list.innerHTML = signals.map((s) => {
        let cls = "neutral";
        if (s.signal.includes("BUY")) cls = "buy";
        else if (s.signal.includes("SELL")) cls = "sell";

        return `
            <div class="scanner-item" onclick="selectPair('${s.pair}')">
                <span class="scanner-pair">${s.pair}</span>
                <span class="scanner-score">Score: ${s.score}</span>
                <span class="scanner-signal ${cls}">${s.signal}</span>
            </div>
        `;
    }).join("");
}

// ===== Actions =====
function selectPair(pair) {
    currentPair = pair;
    document.getElementById("currentPairLabel").textContent = pair;

    // Update active state
    document.querySelectorAll(".pair-item").forEach((el) => {
        el.classList.toggle("active", el.dataset.pair === pair);
    });

    loadData();
}

function selectTimeframe(tf) {
    currentTimeframe = tf;

    document.querySelectorAll(".tf-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.tf === tf);
    });

    loadData();
}

function toggleOverlay(type) {
    overlayVisible[type] = document.getElementById(
        type === "ob" ? "showOB" : type === "fvg" ? "showFVG" : type === "sd" ? "showSD" : "showSweep"
    ).checked;
    drawOverlays();
}

function filterPairs() {
    const query = document.getElementById("pairSearch").value.toUpperCase();
    document.querySelectorAll(".pair-item").forEach((el) => {
        el.style.display = el.dataset.pair.includes(query) ? "" : "none";
    });
}

// ===== Auto Refresh =====
function startAutoRefresh() {
    if (refreshInterval) clearInterval(refreshInterval);
    refreshInterval = setInterval(loadData, 30000); // Refresh every 30 seconds
}

function updateClock() {
    const now = new Date();
    document.getElementById("clock").textContent = now.toUTCString().slice(17, 25) + " UTC";
}
