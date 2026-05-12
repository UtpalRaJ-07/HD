import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import tebsLogo from "../TebsLOGO.png";

const API = `${window.location.protocol}//${window.location.host}`;

const defaultConfig = {
    alert_distance: 3.0,
    confidence: 0.35,
    cooldown: 2.5,
    max_depth: 8.0,
    audio_enabled: true,
    recordings_dir: "",
    cloud_api_base_url: "https://cylinderyasset.tebs.co.in",
};

function formatNearest(value) {
    if (value === null || value === undefined) return "n/a";
    return `${value.toFixed(2)} m`;
}

function useDepthPointCloud(points) {
    const mountRef = useRef(null);
    const pointCloudRef = useRef(null);
    const cameraRef = useRef(null);

    useEffect(() => {
        const mount = mountRef.current;
        if (!mount) return;

        const scene = new THREE.Scene();
        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        const camera = new THREE.PerspectiveCamera(58, 1, 0.1, 40);
        camera.position.set(0, 0.55, 2.45);
        cameraRef.current = camera;

        const geometry = new THREE.BufferGeometry();
        const material = new THREE.PointsMaterial({
            color: 0x8ce6ff,
            size: 2.8,
            transparent: true,
            opacity: 1.0,
            sizeAttenuation: false,
        });
        const pointCloud = new THREE.Points(geometry, material);
        pointCloudRef.current = pointCloud;

        scene.add(new THREE.AmbientLight(0xffffff, 0.85));
        scene.add(pointCloud);

        const grid = new THREE.GridHelper(5, 12, 0x4f7ad3, 0x22385a);
        grid.position.y = -1.1;
        scene.add(grid);

        const rim = new THREE.DirectionalLight(0x7ed2ff, 0.35);
        rim.position.set(-1, 2, 1);
        scene.add(rim);

        mount.innerHTML = "";
        mount.appendChild(renderer.domElement);

        let raf = 0;

        const resize = () => {
            const width = mount.clientWidth;
            const height = Math.max(180, mount.clientHeight);
            renderer.setSize(width, height);
            camera.aspect = width / height;
            camera.updateProjectionMatrix();
        };

        const tick = () => {
            raf = requestAnimationFrame(tick);
            pointCloud.rotation.y += 0.004;
            camera.position.x = Math.sin(performance.now() * 0.00035) * 0.12;
            renderer.render(scene, camera);
        };

        resize();
        tick();
        window.addEventListener("resize", resize);

        return () => {
            cancelAnimationFrame(raf);
            window.removeEventListener("resize", resize);
            renderer.dispose();
            geometry.dispose();
            material.dispose();
            pointCloudRef.current = null;
            cameraRef.current = null;
        };
    }, []);

    useEffect(() => {
        const pointCloud = pointCloudRef.current;
        if (!pointCloud) return;

        if (!points.length) {
            pointCloud.geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array([]), 3));
            return;
        }

        const clamped = points.slice(0, 1800);
        const verts = new Float32Array(clamped.length * 3);

        for (let i = 0; i < clamped.length; i += 1) {
            const [x, y, z] = clamped[i];
            verts[i * 3] = x;
            verts[i * 3 + 1] = y;
            verts[i * 3 + 2] = -Math.min(8, Math.max(0.2, z));
        }

        pointCloud.geometry.setAttribute("position", new THREE.BufferAttribute(verts, 3));
        pointCloud.geometry.attributes.position.needsUpdate = true;
    }, [points]);

    return mountRef;
}

async function post(path, body) {
    const res = await fetch(`${API}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
        throw new Error(`Request failed: ${res.status}`);
    }
    return res.json();
}

function StatusOrb({ state, running }) {
    const tone = running ? "live" : state;
    return <span className={`status-orb ${tone}`} />;
}

export default function App() {
    const [cfg, setCfg] = useState(defaultConfig);
    const [status, setStatus] = useState({
        scan: "OFF",
        persons: 0,
        nearest: null,
        state: "idle",
        message: "Connecting...",
    });
    const [running, setRunning] = useState(false);
    const [recordingActive, setRecordingActive] = useState(false);
    const [recordingFile, setRecordingFile] = useState(null);
    const [recordingSession, setRecordingSession] = useState(null);
    const [recordingRrd, setRecordingRrd] = useState(null);
    const [recordingState, setRecordingState] = useState("idle");
    const [starting, setStarting] = useState(false);
    const [startupError, setStartupError] = useState(null);
    const [compatibilityError, setCompatibilityError] = useState(null);
    const [settingsOpen, setSettingsOpen] = useState(false);
    const [recordingsOpen, setRecordingsOpen] = useState(false);
    const [recordings, setRecordings] = useState([]);
    const [recordingsDir, setRecordingsDir] = useState("");
    const [uploadingSession, setUploadingSession] = useState(null);
    const [uploadingAll, setUploadingAll] = useState(false);
    const [logs, setLogs] = useState([]);
    const [depthPoints, setDepthPoints] = useState([]);
    const [depthSummary, setDepthSummary] = useState({
        valid_count: 0,
        min_m: null,
        median_m: null,
        max_m: null,
    });
    const [rgbFrame, setRgbFrame] = useState(null);
    const [depthFrame, setDepthFrame] = useState(null);
    const [errorLogsOpen, setErrorLogsOpen] = useState(false);
    const [errorSummary, setErrorSummary] = useState(null);
    const [errorLogs, setErrorLogs] = useState([]);
    const [selectedErrorContent, setSelectedErrorContent] = useState(null);
    const startupErrorSeenRef = useRef(null);
    const depthMountRef = useDepthPointCloud(depthPoints);

    const rgbSrc = rgbFrame ? `data:image/jpeg;base64,${rgbFrame}` : null;
    const depthSrc = depthFrame ? `data:image/jpeg;base64,${depthFrame}` : null;

    const noteLog = (line) => setLogs((prev) => [...prev.slice(-260), line]);

    useEffect(() => {
        fetch(`${API}/api/status`)
            .then((r) => r.json())
            .then((data) => {
                setCfg(data.config || defaultConfig);
                if (data.runtime) {
                    setStatus(data.runtime);
                }
                setRunning(Boolean(data.running));
                setStarting(Boolean(data.starting));
                setStartupError(data.startup_error || null);
                setCompatibilityError(data.compatibility_error || null);
                if (data.recording) {
                    setRecordingActive(Boolean(data.recording.active));
                    setRecordingFile(data.recording.file || null);
                    setRecordingSession(data.recording.session || null);
                    setRecordingRrd(data.recording.rrd || null);
                    setRecordingState(data.recording.state || "idle");
                }
            })
            .catch(() => {
                setStatus((prev) => ({ ...prev, message: "Backend not reachable" }));
            });
    }, []);

    useEffect(() => {
        const wsProto = window.location.protocol === "https:" ? "wss:" : "ws:";
        const ws = new WebSocket(`${wsProto}//${window.location.host}/ws/events`);

        ws.onmessage = (event) => {
            const payload = JSON.parse(event.data);
            if (payload.status) {
                setStatus(payload.status);
            }
            setRunning(Boolean(payload.running));
            setStarting(Boolean(payload.starting));
            setStartupError(payload.startup_error || null);
            setCompatibilityError(payload.compatibility_error || null);
            if (payload.startup_error && startupErrorSeenRef.current !== payload.startup_error) {
                startupErrorSeenRef.current = payload.startup_error;
                noteLog(`[ERR] Monitor startup/runtime error: ${payload.startup_error}`);
            }
            if (!payload.startup_error) {
                startupErrorSeenRef.current = null;
            }
            if (payload.recording_active !== undefined) {
                setRecordingActive(Boolean(payload.recording_active));
            }
            if (payload.recording_file !== undefined) {
                setRecordingFile(payload.recording_file);
            }
            if (payload.recording_session !== undefined) {
                setRecordingSession(payload.recording_session);
            }
            if (payload.recording_rrd !== undefined) {
                setRecordingRrd(payload.recording_rrd);
            }
            if (payload.recording_state !== undefined) {
                setRecordingState(payload.recording_state || "idle");
            }
            if (payload.logs && payload.logs.length > 0) {
                setLogs((prev) => [...prev.slice(-260), ...payload.logs]);
            }
            if (payload.depth_points) {
                setDepthPoints(payload.depth_points);
            }
            if (payload.depth_summary) {
                setDepthSummary(payload.depth_summary);
            }
            if (payload.rgb_frame) {
                setRgbFrame(payload.rgb_frame);
            }
            if (payload.depth_frame) {
                setDepthFrame(payload.depth_frame);
            }
        };

        ws.onerror = () => {
            setStatus((prev) => ({ ...prev, message: "WebSocket disconnected" }));
        };

        return () => ws.close();
    }, []);

    const saveConfig = async () => {
        try {
            const response = await post("/api/config", cfg);
            setLogs((prev) => [...prev.slice(-260), `[APP] ${response.note}`]);
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] ${err}`]);
        }
    };

    const runAction = async (path, okMessage) => {
        try {
            await post(path);
            setLogs((prev) => [...prev.slice(-260), `[APP] ${okMessage}`]);
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] ${err}`]);
        }
    };

    const fetchRecordings = async () => {
        try {
            const res = await fetch(`${API}/api/recordings/list`);
            if (!res.ok) {
                throw new Error(`Request failed: ${res.status}`);
            }
            const payload = await res.json();
            setRecordings(payload.recordings || []);
            setRecordingsDir(payload.directory || "");
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] ${err}`]);
        }
    };

    const startRecording = async () => {
        try {
            const res = await post("/api/recording/start", {});
            setLogs((prev) => [...prev.slice(-260), `[APP] ${res.message}${res.session_dir ? `: ${res.session_dir}` : ""}`]);
            setRecordingActive(true);
            setRecordingState("pending");
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] ${err}`]);
        }
    };

    const stopRecording = async () => {
        try {
            const res = await post("/api/recording/stop", {});
            setLogs((prev) => [...prev.slice(-260), `[APP] ${res.message}${res.session_dir ? `: ${res.session_dir}` : ""}`]);
            setRecordingActive(false);
            setRecordingState("idle");
            await fetchRecordings();
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] ${err}`]);
        }
    };

    const openRecordings = async () => {
        await fetchRecordings();
        setRecordingsOpen(true);
    };

    const deleteRecording = async (name) => {
        try {
            const res = await fetch(`${API}/api/recordings/${encodeURIComponent(name)}`, {
                method: "DELETE",
            });
            if (!res.ok) {
                throw new Error(`Request failed: ${res.status}`);
            }
            const payload = await res.json();
            setLogs((prev) => [...prev.slice(-260), `[APP] Deleted recording: ${payload.deleted}`]);
            await fetchRecordings();
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] ${err}`]);
        }
    };

    const uploadSession = async (name) => {
        try {
            setUploadingSession(name);
            const res = await post(`/api/cloud/upload/${encodeURIComponent(name)}`);
            const detail = [
                `[APP] Cloud upload success: ${res.session} (${res.zip})`,
                res.upload_url ? `endpoint=${res.upload_url}` : null,
                res.response ? `cloud=${String(res.response).slice(0, 220)}` : null,
            ].filter(Boolean).join(" | ");
            setLogs((prev) => [...prev.slice(-260), detail]);
            await fetchRecordings();
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] ${err}`]);
        } finally {
            setUploadingSession(null);
        }
    };

    const uploadAllSessions = async () => {
        try {
            setUploadingAll(true);
            const res = await post("/api/cloud/upload-all", {});
            setLogs((prev) => [...prev.slice(-260), `[APP] Cloud bulk upload done: uploaded=${res.uploaded}, failed=${res.failed}`]);
            await fetchRecordings();
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] ${err}`]);
        } finally {
            setUploadingAll(false);
        }
    };

    const copyCloudLink = async (url) => {
        if (!url) return;
        try {
            if (navigator?.clipboard?.writeText) {
                await navigator.clipboard.writeText(url);
            } else {
                const ta = document.createElement("textarea");
                ta.value = url;
                ta.setAttribute("readonly", "");
                ta.style.position = "absolute";
                ta.style.left = "-9999px";
                document.body.appendChild(ta);
                ta.select();
                document.execCommand("copy");
                document.body.removeChild(ta);
            }
            setLogs((prev) => [...prev.slice(-260), `[APP] Cloud link copied`]);
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] Copy failed: ${err}`]);
        }
    };

    const openCloudLink = (url) => {
        if (!url) return;
        try {
            window.open(url, "_blank", "noopener,noreferrer");
            setLogs((prev) => [...prev.slice(-260), `[APP] Opened cloud link`]);
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] Open link failed: ${err}`]);
        }
    };

    const fetchErrorLogs = async () => {
        try {
            const res = await fetch(`${API}/api/errors/summary`);
            if (!res.ok) {
                throw new Error(`Request failed: ${res.status}`);
            }
            const payload = await res.json();
            setErrorSummary(payload);
            setErrorLogs(payload.errors || []);
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] Failed to fetch error logs: ${err}`]);
        }
    };

    const viewErrorLog = async (filename) => {
        try {
            const res = await fetch(`${API}/api/errors/${encodeURIComponent(filename)}`);
            if (!res.ok) {
                throw new Error(`Request failed: ${res.status}`);
            }
            const payload = await res.json();
            setSelectedErrorContent(payload.content);
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] Failed to load error: ${err}`]);
        }
    };

    const openErrorLogs = async () => {
        await fetchErrorLogs();
        setErrorLogsOpen(true);
    };

    const copyErrorLog = async (content) => {
        try {
            if (navigator?.clipboard?.writeText) {
                await navigator.clipboard.writeText(content);
            } else {
                const ta = document.createElement("textarea");
                ta.value = content;
                ta.setAttribute("readonly", "");
                ta.style.position = "absolute";
                ta.style.left = "-9999px";
                document.body.appendChild(ta);
                ta.select();
                document.execCommand("copy");
                document.body.removeChild(ta);
            }
            setLogs((prev) => [...prev.slice(-260), `[APP] Error log copied to clipboard`]);
        } catch (err) {
            setLogs((prev) => [...prev.slice(-260), `[ERR] Copy failed: ${err}`]);
        }
    };

    const applySettings = async () => {
        await saveConfig();
        setSettingsOpen(false);
    };

    const statePill = running ? "running" : starting ? "starting" : status.state;
    const depthPointCount = depthPoints.length;
    const depthHint = depthPointCount > 0 ? `${depthPointCount} depth points live` : "No depth points yet. Start monitor and keep object in view.";
    const fmtDepth = (v) => (typeof v === "number" ? `${v.toFixed(2)} m` : "n/a");
    const riskTone =
        status.nearest !== null && status.nearest <= cfg.alert_distance
            ? "risk-high"
            : status.nearest !== null && status.nearest <= cfg.alert_distance * 1.5
                ? "risk-mid"
                : "risk-low";
    const recBadge = recordingState === "active" ? "REC ON" : recordingState === "pending" ? "REC STARTING" : "REC OFF";

    const controlDesk = (
        <section className="glass-card control-stage control-stage-hero">
            <div className="card-title-row">
                <h2>Control Desk</h2>
                <span className={`pill ${recordingState === "active" ? "recording" : recordingState === "pending" ? "starting" : "neutral"}`}>{recBadge}</span>
            </div>

            <div className="btn-grid">
                <button className={`btn strong ${running ? "btn-on" : ""}`} onClick={() => runAction("/api/monitor/start", "Monitor start requested")}>Start</button>
                <button className={`btn btn-stop ${running ? "btn-on" : ""}`} onClick={() => runAction("/api/monitor/stop", "Monitor stop requested")}>Stop</button>
                <button className={`btn btn-rec-start ${recordingState === "active" || recordingState === "pending" ? "btn-on" : ""}`} disabled={!running || recordingActive} onClick={startRecording}>Start Recording</button>
                <button className={`btn btn-rec-stop ${recordingState === "active" ? "btn-live" : ""}`} disabled={!recordingActive} onClick={stopRecording}>Stop Recording</button>
                <button className="btn" onClick={() => runAction("/api/monitor/toggle-scan", "Scan toggled")}>Toggle Scan</button>
                <button className="btn" onClick={() => runAction("/api/device/check", "Device check complete")}>Device Check</button>
                <button className="btn" onClick={() => runAction("/api/camera/test", "Camera test launched")}>Camera Test</button>
                <button className="btn" onClick={openRecordings}>Saved Clips</button>
                <button className="btn" onClick={openErrorLogs}>Error Logs</button>
                <button className="btn strong" onClick={() => setSettingsOpen(true)}>Settings</button>
            </div>
        </section>
    );

    return (
        <div className="page-root">
            <div className="bg-flares" aria-hidden="true">
                <span className="flare flare-a" />
                <span className="flare flare-b" />
                <span className="flare flare-c" />
            </div>

            <header className="hero">
                <div className="brand-chip">
                    <div className="logo-mark" aria-hidden="true">
                        <img className="logo-image" src={tebsLogo} alt="" />
                    </div>
                    <div className="brand-text">
                        <h1>TEBS HUMDETECTOR</h1>
                        <p>Live RGB, depth and operator safety monitor</p>
                    </div>
                </div>
                {controlDesk}
                <div className="hero-status">
                    <div className="hero-status-line">
                        <StatusOrb state={status.state} running={running} />
                        <strong>{running ? "LIVE" : starting ? "STARTING" : "IDLE"}</strong>
                    </div>
                    <small>{compatibilityError ? `Compatibility error: ${compatibilityError}` : startupError ? `Startup error: ${startupError}` : status.message}</small>
                </div>
            </header>

            <section className="shelf">
                <article className="shelf-item">
                    <label>Scan</label>
                    <strong>{status.scan}</strong>
                </article>
                <article className="shelf-item">
                    <label>Persons</label>
                    <strong>{status.persons ?? 0}</strong>
                </article>
                <article className="shelf-item">
                    <label>Nearest</label>
                    <strong>{formatNearest(status.nearest)}</strong>
                </article>
                <article className={`shelf-item ${riskTone}`}>
                    <label>Risk State</label>
                    <strong>
                        {riskTone === "risk-high" ? "DANGER" : riskTone === "risk-mid" ? "CAUTION" : "SAFE"}
                    </strong>
                </article>
            </section>

            <main className="layout-grid">
                <section className="glass-card video-stage">
                    <div className="card-title-row">
                        <h2>Live Monitor</h2>
                        <span className={`pill ${statePill}`}>{compatibilityError ? "Compatibility blocked" : startupError ? "Startup failed" : status.message}</span>
                    </div>
                    <div className="video-wrap">
                        {rgbSrc ? (
                            <img className="rgb-panel" src={rgbSrc} alt="RGB live stream" />
                        ) : (
                            <div className="rgb-panel" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#8899aa', fontSize: '0.9rem' }}>Waiting for RGB feed...</div>
                        )}
                        <div className="inset-shell">
                            {depthSrc ? (
                                <img className="depth-inset" src={depthSrc} alt="Depth inset stream" />
                            ) : (
                                <div className="depth-inset" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#8899aa', fontSize: '0.75rem' }}>Depth</div>
                            )}
                            <span>Depth Inset</span>
                        </div>
                    </div>
                    <div className="monitor-bar">
                        <span>Primary feed: RGB</span>
                        <span>Inset: Depth</span>
                        <span>3D sync: {depthPoints.length} points</span>
                        <span className={recordingActive ? "recording-tag live" : "recording-tag"}>
                            {recordingActive
                                ? `Recording: ${recordingSession || "active"} (${recordingFile || "rgb.mp4"}${recordingRrd ? ` + ${recordingRrd}` : ""})`
                                : "Recording: Off"}
                        </span>
                    </div>
                </section>

                <aside className="right-stack">
                    <section className="glass-card depth-3d">
                        <div className="card-title-row">
                            <h2>Depth 3D</h2>
                            <span className="pill neutral">Three.js</span>
                        </div>
                        <div className="depth-canvas-wrap">
                            {depthSrc ? (
                                <img className="depth-canvas-preview" src={depthSrc} alt="Depth preview" />
                            ) : (
                                <div className="depth-canvas-preview" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#8899aa', fontSize: '0.8rem' }}>Depth preview</div>
                            )}
                            <div className="depth-canvas" ref={depthMountRef} />
                            <div className={`depth-hint ${depthPointCount > 0 ? "ok" : "empty"}`}>{depthHint}</div>
                        </div>
                        <div className="depth-stats">
                            <span>Valid: {depthSummary.valid_count ?? 0}</span>
                            <span>Min: {fmtDepth(depthSummary.min_m)}</span>
                            <span>Median: {fmtDepth(depthSummary.median_m)}</span>
                            <span>Max: {fmtDepth(depthSummary.max_m)}</span>
                        </div>
                        <p className="panel-note">
                            Live point cloud from OAK-D depth map, sampled for stable frame rate.
                        </p>
                    </section>

                    <section className="glass-card log-stage">
                        <div className="card-title-row">
                            <h2>Live Logs</h2>
                            <button className="btn tiny" onClick={() => setLogs([])}>Clear</button>
                        </div>
                        <div className="log-box">
                            {logs.length === 0 ? <p className="muted">No logs yet</p> : null}
                            {logs.map((line, idx) => (
                                <div key={`${idx}-${line.slice(0, 12)}`} className="log-line">{line}</div>
                            ))}
                        </div>
                    </section>
                </aside>
            </main>

            {settingsOpen ? (
                <div className="dialog-backdrop" role="dialog" aria-modal="true" aria-label="Operator settings dialog">
                    <section className="dialog-card">
                        <div className="card-title-row">
                            <h2>Operator Settings</h2>
                            <button className="btn tiny" onClick={() => setSettingsOpen(false)}>Close</button>
                        </div>

                        <div className="field-grid field-grid-dialog">
                            <label>
                                Alert Distance (m)
                                <input
                                    type="number"
                                    step="0.1"
                                    value={cfg.alert_distance}
                                    onChange={(e) => setCfg({ ...cfg, alert_distance: Number(e.target.value) })}
                                />
                            </label>
                            <label>
                                Confidence (0-1)
                                <input
                                    type="number"
                                    step="0.01"
                                    value={cfg.confidence}
                                    onChange={(e) => setCfg({ ...cfg, confidence: Number(e.target.value) })}
                                />
                            </label>
                            <label>
                                Cooldown (s)
                                <input
                                    type="number"
                                    step="0.1"
                                    value={cfg.cooldown}
                                    onChange={(e) => setCfg({ ...cfg, cooldown: Number(e.target.value) })}
                                />
                            </label>
                            <label>
                                Max Depth (m)
                                <input
                                    type="number"
                                    step="0.1"
                                    value={cfg.max_depth}
                                    onChange={(e) => setCfg({ ...cfg, max_depth: Number(e.target.value) })}
                                />
                            </label>
                            <label className="toggle-line">
                                <input
                                    type="checkbox"
                                    checked={cfg.audio_enabled}
                                    onChange={(e) => setCfg({ ...cfg, audio_enabled: e.target.checked })}
                                />
                                Enable alert audio
                            </label>
                            <label className="full-row">
                                Recordings Folder
                                <input
                                    type="text"
                                    value={cfg.recordings_dir ?? ""}
                                    onChange={(e) => setCfg({ ...cfg, recordings_dir: e.target.value })}
                                    placeholder="Leave blank for default d:/human detector/HUMDETECTOR"
                                />
                            </label>
                            <label className="full-row">
                                Cloud API URL
                                <input
                                    type="text"
                                    value={cfg.cloud_api_base_url ?? ""}
                                    onChange={(e) => setCfg({ ...cfg, cloud_api_base_url: e.target.value })}
                                    placeholder="https://your-domain (endpoint /api/Video/UploadZipFile is auto-appended)"
                                />
                            </label>
                        </div>

                        <div className="dialog-actions">
                            <button className="btn" onClick={() => setSettingsOpen(false)}>Cancel</button>
                            <button className="btn strong" onClick={applySettings}>Save and Apply</button>
                        </div>
                    </section>
                </div>
            ) : null}

            {recordingsOpen ? (
                <div className="dialog-backdrop" role="dialog" aria-modal="true" aria-label="Saved recordings dialog">
                    <section className="dialog-card">
                        <div className="card-title-row">
                            <h2>Saved Recordings</h2>
                            <div style={{ display: "flex", gap: "8px" }}>
                                <button className="btn tiny" disabled={uploadingAll} onClick={uploadAllSessions}>
                                    {uploadingAll ? "Uploading All..." : "Upload All"}
                                </button>
                                <button className="btn tiny" onClick={() => setRecordingsOpen(false)}>Close</button>
                            </div>
                        </div>
                        <p className="panel-note">Folder: {recordingsDir || "Default"}</p>
                        <div className="recordings-list">
                            {recordings.length === 0 ? <p className="muted">No recordings found</p> : null}
                            {recordings.map((clip) => (
                                <div key={clip.name} className="recording-row">
                                    <div className="recording-meta">
                                        <strong>{clip.name}</strong>
                                        <span>{clip.size_mb?.toFixed(2)} MB</span>
                                        <span>RGB: {clip.files?.rgb || "n/a"}</span>
                                        <span>RRD: {clip.files?.rrd || "n/a"}</span>
                                        <span>ZIP: {clip.files?.zip || "(will be generated on upload)"}</span>
                                        <span>Cloud URL: {clip.files?.cloud_url || "(upload not done yet)"}</span>
                                    </div>
                                    <div style={{ display: "flex", gap: "8px" }}>
                                        <button
                                            className="btn tiny"
                                            disabled={clip.active || uploadingSession === clip.name}
                                            onClick={() => uploadSession(clip.name)}
                                        >
                                            {uploadingSession === clip.name ? "Uploading..." : "Upload To Cloud"}
                                        </button>
                                        <button
                                            className="btn tiny"
                                            disabled={!clip.files?.cloud_url}
                                            onClick={() => copyCloudLink(clip.files?.cloud_url)}
                                        >
                                            Copy Link
                                        </button>
                                        <button
                                            className="btn tiny"
                                            disabled={!clip.files?.cloud_url}
                                            onClick={() => openCloudLink(clip.files?.cloud_url)}
                                        >
                                            Open Link
                                        </button>
                                        <button
                                            className="btn tiny"
                                            disabled={clip.active}
                                            onClick={() => deleteRecording(clip.name)}
                                        >
                                            {clip.active ? "Recording..." : "Delete"}
                                        </button>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </section>
                </div>
            ) : null}

            {errorLogsOpen ? (
                <div className="dialog-backdrop" role="dialog" aria-modal="true" aria-label="Error logs dialog">
                    <section className="dialog-card">
                        <div className="card-title-row">
                            <h2>Error Logs</h2>
                            <button className="btn tiny" onClick={() => setErrorLogsOpen(false)}>Close</button>
                        </div>

                        {errorSummary ? (
                            <>
                                <div className="panel-note" style={{ marginBottom: "16px" }}>
                                    <p><strong>Session:</strong> {errorSummary.session_id}</p>
                                    <p><strong>Total Errors:</strong> {errorSummary.error_count}</p>
                                    <p><strong>Location:</strong> {errorSummary.log_directory}</p>
                                </div>

                                {selectedErrorContent ? (
                                    <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                                        <div style={{ display: "flex", gap: "8px", justifyContent: "space-between", alignItems: "center" }}>
                                            <button className="btn tiny" onClick={() => setSelectedErrorContent(null)}>← Back to List</button>
                                            <button className="btn tiny" onClick={() => copyErrorLog(selectedErrorContent)}>Copy to Clipboard</button>
                                        </div>
                                        <div className="log-box" style={{ maxHeight: "500px", overflow: "auto", whiteSpace: "pre-wrap", fontFamily: "monospace", fontSize: "0.85rem" }}>
                                            {selectedErrorContent}
                                        </div>
                                    </div>
                                ) : (
                                    <div className="recordings-list">
                                        {errorLogs.length === 0 ? (
                                            <div style={{ padding: "24px", textAlign: "center", color: "#4ade80" }}>
                                                <p style={{ fontSize: "1.1rem", marginBottom: "8px" }}>✓ No errors logged</p>
                                                <p style={{ fontSize: "0.9rem", color: "#94a3b8" }}>System is running smoothly!</p>
                                            </div>
                                        ) : (
                                            errorLogs.map((error) => (
                                                <div key={error.filename} className="recording-row">
                                                    <div className="recording-meta">
                                                        <strong>{error.filename}</strong>
                                                        <span>{(error.size / 1024).toFixed(2)} KB</span>
                                                        <span>{new Date(error.modified * 1000).toLocaleString()}</span>
                                                    </div>
                                                    <div style={{ display: "flex", gap: "8px" }}>
                                                        <button
                                                            className="btn tiny"
                                                            onClick={() => viewErrorLog(error.filename)}
                                                        >
                                                            View Details
                                                        </button>
                                                    </div>
                                                </div>
                                            ))
                                        )}
                                    </div>
                                )}
                            </>
                        ) : (
                            <p className="muted">Loading error logs...</p>
                        )}
                    </section>
                </div>
            ) : null}
        </div>
    );
}
