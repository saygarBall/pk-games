// =========================================================================
//  ปฏิบัติการ ล่าฆ่า บ้า โหด - Client-Side Audio & Multiplayer Game Engine
// ดึงสถาปัตยกรรมระบบเสียง Client-Side (IndexedDB + Cache API + Web Audio 3D)
// จากโปรเจกต์ต้นแบบ เพื่อเล่นเสียงจากเครื่องผู้เล่นโดยตรง ลดภาระเซิร์ฟเวอร์สูงสุด
// =========================================================================

function getAppUrl(path) {
    if (!path) return '';
    if (path.startsWith('http://') || path.startsWith('https://')) return path;
    const base = (window.APP_BASE || '').replace(/\/$/, '');
    if (base && path.startsWith('/') && !path.startsWith(base + '/')) {
        return base + path;
    }
    return path;
}

function createAudioContext() {
    const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent);
    if (!isMobile) {
        try {
            return new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 48000 });
        } catch (e) {}
    }
    return new (window.AudioContext || window.webkitAudioContext)();
}

let audioCtx = createAudioContext();
let masterGainNode = audioCtx.createGain();
masterGainNode.gain.value = 1.0;

// ระบบเอฟเฟกต์เสียงทุ้มก้องในหัวเมื่อนอนหมดสติ (Unconscious Muffled Low-Pass + Echo Filter)
let downedLowpassFilter = audioCtx.createBiquadFilter();
downedLowpassFilter.type = "lowpass";
downedLowpassFilter.frequency.value = 22000;
downedLowpassFilter.Q.value = 1.0;

let downedPeakingFilter = audioCtx.createBiquadFilter();
downedPeakingFilter.type = "peaking";
downedPeakingFilter.frequency.value = 160;
downedPeakingFilter.Q.value = 1.2;
downedPeakingFilter.gain.value = 0.0;

let downedDelayNode = audioCtx.createDelay(1.0);
downedDelayNode.delayTime.value = 0.14;
let downedFeedbackGain = audioCtx.createGain();
downedFeedbackGain.gain.value = 0.0;
let downedWetGain = audioCtx.createGain();
downedWetGain.gain.value = 0.0;

function connectMasterAudioChain() {
    try {
        masterGainNode.disconnect();
    } catch (e) {}
    masterGainNode.connect(downedLowpassFilter);
    downedLowpassFilter.connect(downedPeakingFilter);
    downedPeakingFilter.connect(audioCtx.destination);

    // Echo / Reverb loop สำหรับตอนนอนหมดสติให้เสียงก้องๆ พร่ามัว
    downedPeakingFilter.connect(downedDelayNode);
    downedDelayNode.connect(downedFeedbackGain);
    downedFeedbackGain.connect(downedDelayNode);
    downedDelayNode.connect(downedWetGain);
    downedWetGain.connect(audioCtx.destination);
}
connectMasterAudioChain();

function setUnconsciousAudioEffect(isDowned) {
    try {
        if (!audioCtx) return;
        const now = audioCtx.currentTime;
        if (isDowned) {
            // ตัดย่านเสียงแหลมออกทั้งหมด เหลือแต่ย่านความถี่ต่ำทุ้มๆ (240 Hz) + เสียงก้องในหัว
            downedLowpassFilter.frequency.cancelScheduledValues(now);
            downedLowpassFilter.frequency.setValueAtTime(downedLowpassFilter.frequency.value, now);
            downedLowpassFilter.frequency.exponentialRampToValueAtTime(240, now + 0.15);

            downedLowpassFilter.Q.cancelScheduledValues(now);
            downedLowpassFilter.Q.setValueAtTime(downedLowpassFilter.Q.value, now);
            downedLowpassFilter.Q.linearRampToValueAtTime(3.8, now + 0.15);

            downedPeakingFilter.gain.cancelScheduledValues(now);
            downedPeakingFilter.gain.setValueAtTime(downedPeakingFilter.gain.value, now);
            downedPeakingFilter.gain.linearRampToValueAtTime(8.5, now + 0.15);

            downedFeedbackGain.gain.cancelScheduledValues(now);
            downedFeedbackGain.gain.setValueAtTime(downedFeedbackGain.gain.value, now);
            downedFeedbackGain.gain.linearRampToValueAtTime(0.48, now + 0.15);

            downedWetGain.gain.cancelScheduledValues(now);
            downedWetGain.gain.setValueAtTime(downedWetGain.gain.value, now);
            downedWetGain.gain.linearRampToValueAtTime(0.55, now + 0.15);
        } else {
            // คืนค่าเสียงใสคมชัดปกติเมื่อฟื้นคืนสติ
            downedLowpassFilter.frequency.cancelScheduledValues(now);
            downedLowpassFilter.frequency.setValueAtTime(downedLowpassFilter.frequency.value, now);
            downedLowpassFilter.frequency.exponentialRampToValueAtTime(22000, now + 0.15);

            downedLowpassFilter.Q.cancelScheduledValues(now);
            downedLowpassFilter.Q.setValueAtTime(downedLowpassFilter.Q.value, now);
            downedLowpassFilter.Q.linearRampToValueAtTime(0.7, now + 0.15);

            downedPeakingFilter.gain.cancelScheduledValues(now);
            downedPeakingFilter.gain.setValueAtTime(downedPeakingFilter.gain.value, now);
            downedPeakingFilter.gain.linearRampToValueAtTime(0.0, now + 0.15);

            downedFeedbackGain.gain.cancelScheduledValues(now);
            downedFeedbackGain.gain.setValueAtTime(downedFeedbackGain.gain.value, now);
            downedFeedbackGain.gain.linearRampToValueAtTime(0.0, now + 0.15);

            downedWetGain.gain.cancelScheduledValues(now);
            downedWetGain.gain.setValueAtTime(downedWetGain.gain.value, now);
            downedWetGain.gain.linearRampToValueAtTime(0.0, now + 0.15);
        }
    } catch (e) {}
}

async function ensureAudioContext() {
    try {
        if (!audioCtx || audioCtx.state === 'closed') {
            audioCtx = createAudioContext();
            masterGainNode = audioCtx.createGain();
            masterGainNode.gain.value = 1.0;
            downedLowpassFilter = audioCtx.createBiquadFilter();
            downedLowpassFilter.type = "lowpass";
            downedLowpassFilter.frequency.value = 22000;
            downedPeakingFilter = audioCtx.createBiquadFilter();
            downedPeakingFilter.type = "peaking";
            downedPeakingFilter.frequency.value = 160;
            downedDelayNode = audioCtx.createDelay(1.0);
            downedDelayNode.delayTime.value = 0.14;
            downedFeedbackGain = audioCtx.createGain();
            downedFeedbackGain.gain.value = 0.0;
            downedWetGain = audioCtx.createGain();
            downedWetGain.gain.value = 0.0;
            connectMasterAudioChain();
        }
        if (audioCtx.state === 'suspended') {
            await audioCtx.resume();
        }
    } catch (e) {}
}

const audioCache = {};
const failedAudioKeys = new Set();

function normalizeAudioKey(input) {
    if (!input) return "";
    let s = String(input).trim().replace(/\\/g, '/');
    if (s.includes(',')) {
        let parts = s.split(',').map(p => p.trim()).filter(p => p.endsWith('.ogg') || p.endsWith('.wav') || p.endsWith('.mp3'));
        if (parts.length > 0) s = parts[0];
    }
    s = s.split('?')[0];
    if (s.includes('/api/audio/')) {
        s = s.split('/api/audio/').pop();
    }
    try { s = decodeURIComponent(s); } catch (e) {}
    return s.split('/').pop().toLowerCase();
}

// ==========================================
//  CLIENT-SIDE PERSISTENT SOUND STORAGE (Cache API & IndexedDB)
// ==========================================
const SoundStorage = {
    cacheName: 'pk-games-audio-v1',
    isCacheSupported: (typeof window !== 'undefined' && 'caches' in window),
    idb: null,
    initPromise: null,
    cachedKeys: new Set(),

    init() {
        if (this.initPromise) return this.initPromise;
        this.initPromise = (async () => {
            if (typeof window !== 'undefined' && 'indexedDB' in window) {
                try {
                    this.idb = await new Promise((resolve) => {
                        const req = indexedDB.open("PKGamesAudioDB", 1);
                        req.onupgradeneeded = (e) => {
                            const db = e.target.result;
                            if (!db.objectStoreNames.contains("audio_files")) {
                                db.createObjectStore("audio_files");
                            }
                        };
                        req.onsuccess = () => resolve(req.result);
                        req.onerror = () => resolve(null);
                    });
                    if (this.idb) {
                        try {
                            await new Promise((resolve) => {
                                const tx = this.idb.transaction("audio_files", "readonly");
                                const store = tx.objectStore("audio_files");
                                const req = store.getAllKeys();
                                req.onsuccess = () => {
                                    if (req.result && Array.isArray(req.result)) {
                                        req.result.forEach(k => this.cachedKeys.add(k));
                                    }
                                    resolve();
                                };
                                req.onerror = () => resolve();
                            });
                        } catch (e) {}
                    }
                } catch (e) {}
            }
            if (this.isCacheSupported) {
                try {
                    const cache = await caches.open(this.cacheName);
                    const keys = await cache.keys();
                    keys.forEach(k => {
                        if (k.url) {
                            let key = normalizeAudioKey(k.url);
                            if (key) this.cachedKeys.add(key);
                        }
                    });
                } catch (e) {}
            }
        })();
        return this.initPromise;
    },

    async getAudioArrayBuffer(input) {
        let key = normalizeAudioKey(input);
        if (!key) return null;
        await this.init();
        if (!this.cachedKeys.has(key)) return null;

        if (this.idb) {
            try {
                let buffer = await new Promise((resolve) => {
                    const tx = this.idb.transaction("audio_files", "readonly");
                    const store = tx.objectStore("audio_files");
                    const req = store.get(key);
                    req.onsuccess = () => resolve(req.result || null);
                    req.onerror = () => resolve(null);
                });
                if (buffer) return buffer;
            } catch (e) {}
        }

        if (this.isCacheSupported) {
            try {
                const cache = await caches.open(this.cacheName);
                let match = await cache.match(input);
                if (!match && !input.startsWith('http')) {
                    match = await cache.match(getAppUrl(`/api/audio/${encodeURIComponent(key)}`));
                }
                if (match) {
                    const ab = await match.arrayBuffer();
                    if (this.idb) {
                        try {
                            const tx = this.idb.transaction("audio_files", "readwrite");
                            tx.objectStore("audio_files").put(ab, key);
                        } catch (err) {}
                    }
                    return ab;
                }
            } catch (e) {}
        }
        return null;
    },

    async saveAudioArrayBuffer(input, arrayBuffer, responseToClone = null, fullUrl = null) {
        await this.init();
        let key = normalizeAudioKey(input);
        if (!key || !arrayBuffer) return;
        this.cachedKeys.add(key);

        if (this.idb) {
            try {
                const tx = this.idb.transaction("audio_files", "readwrite");
                tx.objectStore("audio_files").put(arrayBuffer, key);
            } catch (e) {}
        }

        if (this.isCacheSupported) {
            try {
                const cache = await caches.open(this.cacheName);
                let targetUrl = fullUrl || getAppUrl(`/api/audio/${encodeURIComponent(key)}`);
                if (responseToClone) {
                    await cache.put(targetUrl, responseToClone);
                } else {
                    const resp = new Response(arrayBuffer, {
                        headers: { 'Content-Type': 'audio/ogg', 'Cache-Control': 'public, max-age=31536000' }
                    });
                    await cache.put(targetUrl, resp);
                }
            } catch (e) {}
        }
    },

    hasAudio(input) {
        let key = normalizeAudioKey(input);
        if (!key) return false;
        return this.cachedKeys.has(key);
    },

    async getAudioBlobUrl(input) {
        const buffer = await this.getAudioArrayBuffer(input);
        if (buffer) {
            const blob = new Blob([buffer], { type: 'audio/ogg' });
            return URL.createObjectURL(blob);
        }
        return null;
    },

    async cacheUrlInBackground(url, inputKey = null) {
        try {
            let key = inputKey ? normalizeAudioKey(inputKey) : normalizeAudioKey(url);
            if (!key || this.hasAudio(key)) return;
            const resp = await fetch(url);
            if (!resp.ok || resp.status === 204) return;
            const clone = this.isCacheSupported ? resp.clone() : null;
            const buffer = await resp.arrayBuffer();
            await this.saveAudioArrayBuffer(key, buffer, clone, url);
        } catch (e) {}
    }
};

SoundStorage.init();
let masterSfxVol = 1.0;

function triggerVisualVFX(filename) {
    const overlay = document.getElementById('vfx-overlay');
    if (!overlay || !filename) return;
    overlay.style.transition = 'none';
    overlay.style.opacity = '0.35';
    if (filename.includes('fire') || filename.includes('shot') || filename.includes('rifle') || filename.includes('pistol') || filename.includes('gun')) {
        overlay.style.backgroundColor = '#ff9900';
    } else if (filename.includes('hit') || filename.includes('impact')) {
        overlay.style.backgroundColor = '#dc2626';
    } else {
        overlay.style.opacity = '0';
        return;
    }
    setTimeout(() => {
        overlay.style.transition = 'opacity 0.25s ease-out';
        overlay.style.opacity = '0';
    }, 40);
}

async function playSFXPanned(filename, panValue = 0, volValue = 1.0, playbackRate = 1.0) {
    if (!filename || filename === "none") return;
    if (typeof filename === 'string' && filename.includes(',')) {
        let parts = filename.split(',').map(s => s.trim()).filter(s => s.endsWith('.ogg') || s.endsWith('.wav') || s.endsWith('.mp3'));
        filename = parts.length > 0 ? parts[0] : filename.split(',')[0].trim();
    }

    let soundKey = normalizeAudioKey(filename);
    if (!soundKey || failedAudioKeys.has(soundKey)) return;

    let targetVol = Math.max(0, Math.min(1.0, volValue * masterSfxVol));
    await ensureAudioContext();

    try {
        if (!audioCache[soundKey]) {
            let arrayBuffer = await SoundStorage.getAudioArrayBuffer(soundKey);
            if (!arrayBuffer) {
                let url = getAppUrl(`/api/audio/${encodeURIComponent(filename)}`);
                let response = await fetch(url);
                if (!response.ok || response.status === 204) {
                    failedAudioKeys.add(soundKey);
                    return;
                }
                let respClone = SoundStorage.isCacheSupported ? response.clone() : null;
                arrayBuffer = await response.arrayBuffer();
                SoundStorage.saveAudioArrayBuffer(soundKey, arrayBuffer.slice(0), respClone, url);
            }
            audioCache[soundKey] = await audioCtx.decodeAudioData(arrayBuffer.slice(0));
        }

        let source = audioCtx.createBufferSource();
        source.buffer = audioCache[soundKey];
        if (playbackRate && playbackRate !== 1.0) {
            source.playbackRate.value = Math.max(0.5, Math.min(2.5, playbackRate));
        }

        let panner = audioCtx.createStereoPanner();
        panner.pan.value = Math.max(-1.0, Math.min(1.0, panValue));

        let gainNode = audioCtx.createGain();
        gainNode.gain.value = targetVol;

        source.connect(panner);
        panner.connect(gainNode);
        gainNode.connect(masterGainNode);

        source.onended = () => {
            try {
                source.disconnect();
                panner.disconnect();
                gainNode.disconnect();
            } catch (e) {}
        };
        source.start(0);
        triggerVisualVFX(filename);
    } catch (e) {
        try {
            let fallbackUrl = getAppUrl(`/api/audio/${encodeURIComponent(filename)}`);
            let fallbackAudio = new Audio(fallbackUrl);
            fallbackAudio.volume = targetVol;
            if (playbackRate && playbackRate !== 1.0) {
                fallbackAudio.playbackRate = Math.max(0.5, Math.min(2.5, playbackRate));
            }
            fallbackAudio.play().catch(() => {});
        } catch (err) {}
    }
}

// ==========================================
//  AMBIENT CROSSFADE AUDIO SYSTEM
// ==========================================
const ambientSystem = {
    audio1: new Audio(),
    audio2: new Audio(),
    active: 1,
    fadeTime: 1.5,
    targetVol: 0.45,
    currentUrl: "",
    currentTrack: "",
    currentBlobUrl: null,

    init: function() {
        this.audio1.addEventListener('timeupdate', () => this.checkLoop(this.audio1, this.audio2));
        this.audio2.addEventListener('timeupdate', () => this.checkLoop(this.audio2, this.audio1));
        this.connectWebAudioRouting();
        const unlock = () => {
            ensureAudioContext();
            this.connectWebAudioRouting();
            if (this.currentUrl && !this.currentUrl.endsWith("/none")) {
                let cur = this.active === 1 ? this.audio2 : this.audio1;
                let other = this.active === 1 ? this.audio1 : this.audio2;
                if (cur.paused && other.paused) {
                    this.play(this.currentUrl, true);
                }
            }
        };
        document.addEventListener('keydown', unlock);
        document.addEventListener('click', unlock);
        document.addEventListener('touchstart', unlock, { passive: true });
        document.addEventListener('pointerdown', unlock, { passive: true });
    },

    connectWebAudioRouting: function() {
        try {
            if (!this.srcNode1 && audioCtx) {
                this.srcNode1 = audioCtx.createMediaElementSource(this.audio1);
                this.srcNode1.connect(masterGainNode);
            }
            if (!this.srcNode2 && audioCtx) {
                this.srcNode2 = audioCtx.createMediaElementSource(this.audio2);
                this.srcNode2.connect(masterGainNode);
            }
        } catch (e) {}
    },

    play: async function(url, force = false) {
        if (!url || url === "" || url === "none" || url.endsWith("/none")) return;
        let soundKey = normalizeAudioKey(url);
        let cleanUrl = url.startsWith('/api/audio/') ? url : `/api/audio/${encodeURIComponent(soundKey)}`;
        cleanUrl = getAppUrl(cleanUrl);
        let trackName = soundKey;

        if (!force && this.currentTrack === trackName && (!this.audio1.paused || !this.audio2.paused)) {
            return;
        }
        this.currentUrl = cleanUrl;
        this.currentTrack = trackName;

        let p = this.active === 1 ? this.audio1 : this.audio2;
        let n = this.active === 1 ? this.audio2 : this.audio1;

        let playSource = (src) => {
            n.src = src;
            n.loop = false;
            n.currentTime = 0;
            let pr = n.play();
            if (pr !== undefined) {
                pr.then(() => {
                    this.fadeIn(n);
                    this.fadeOut(p);
                    this.active = this.active === 1 ? 2 : 1;
                }).catch(() => {});
            }
        };

        try {
            let blobUrl = await SoundStorage.getAudioBlobUrl(soundKey);
            if (blobUrl) {
                this.currentBlobUrl = blobUrl;
                playSource(blobUrl);
            } else {
                this.currentBlobUrl = null;
                playSource(cleanUrl);
                SoundStorage.cacheUrlInBackground(cleanUrl, soundKey);
            }
        } catch (e) {
            playSource(cleanUrl);
        }
    },

    checkLoop: function(p, n) {
        if (!p.duration || p.paused) return;
        if (p.duration < 4.0) { p.loop = true; return; }
        if (p.currentTime >= p.duration - this.fadeTime) {
            if (n.paused) {
                let loopSrc = this.currentBlobUrl || this.currentUrl;
                n.src = loopSrc;
                n.loop = false;
                n.currentTime = 0;
                n.play().catch(() => {});
                this.fadeIn(n);
                this.fadeOut(p);
                this.active = this.active === 1 ? 2 : 1;
            }
        }
    },

    fadeIn: function(a) {
        if (a.fadeInterval) clearInterval(a.fadeInterval);
        a.volume = 0;
        let v = 0;
        let step = this.targetVol / 15;
        a.fadeInterval = setInterval(() => {
            v += step;
            if (v >= this.targetVol) {
                a.volume = this.targetVol;
                clearInterval(a.fadeInterval);
            } else {
                a.volume = v;
            }
        }, 80);
    },

    fadeOut: function(a) {
        if (!a.src || a.paused) return;
        if (a.fadeInterval) clearInterval(a.fadeInterval);
        let v = a.volume;
        let step = v / 15;
        a.fadeInterval = setInterval(() => {
            v -= step;
            if (v <= 0.03) {
                a.volume = 0;
                a.pause();
                clearInterval(a.fadeInterval);
            } else {
                a.volume = v;
            }
        }, 80);
    }
};
ambientSystem.init();

function getRelativeStepOffsets(tx, ty) {
    const dx = tx - playerState.x;
    const dy = ty - playerState.y;
    const rad = ((playerState.angle || 0) * Math.PI) / 180;
    const fx = Math.round(Math.sin(rad));
    const fy = Math.round(Math.cos(rad));
    const rx = Math.round(Math.sin(rad + Math.PI / 2));
    const ry = Math.round(Math.cos(rad + Math.PI / 2));
    return {
        forwardSteps: dx * fx + dy * fy, // > 0 = หน้า, < 0 = หลัง
        rightSteps: dx * rx + dy * ry,   // > 0 = ขวา, < 0 = ซ้าย
        dist: Math.sqrt(dx * dx + dy * dy)
    };
}

function calculateSpatialPanVol(ox, oy, px, py, angle, maxDist = 40.0) {
    let dx = ox - px;
    let dy = oy - py;
    let dist = Math.sqrt(dx * dx + dy * dy);
    if (dist === 0) return { pan: 0.0, vol: 1.0, dist: 0, rightSteps: 0, forwardSteps: 0 };
    if (dist > maxDist) return { pan: 0.0, vol: 0.0, dist: dist, rightSteps: 0, forwardSteps: 0 };

    const rad = ((angle || 0) * Math.PI) / 180;
    const fx = Math.round(Math.sin(rad));
    const fy = Math.round(Math.cos(rad));
    const rx = Math.round(Math.sin(rad + Math.PI / 2));
    const ry = Math.round(Math.cos(rad + Math.PI / 2));

    const forwardSteps = dx * fx + dy * fy;
    const rightSteps = dx * rx + dy * ry;

    // ปรับการแยกเสียงซ้าย-ขวา (Stereo Panning) ให้คมชัดแม่นยำตามจำนวนก้าวด้านซ้าย/ขวา:
    // จะอยู่ตรงกลางหู (pan = 0.0) เฉพาะเมื่อเป้าหมายอยู่ในแนวเส้นยิงตรงหน้าเป๊ะ (rightSteps === 0) เท่านั้น!
    // หากเยื้องซ้ายหรือขวาแม้แต่ 1 ก้าว จะแพนไปหูซ้ายหรือขวาอย่างชัดเจนทันที (อย่างน้อย ±0.42) เพื่อให้เล็งยิงไม่พลาด
    let pan = 0.0;
    if (rightSteps !== 0) {
        const sign = rightSteps > 0 ? 1.0 : -1.0;
        const absRight = Math.abs(rightSteps);
        const ratio = absRight / Math.max(1.0, absRight + Math.abs(forwardSteps) * 0.35);
        pan = sign * Math.min(1.0, Math.max(0.42, 0.32 + ratio * 0.68));
    }

    // คำนวณความดังตามระยะทางจริงแบบลดหลั่นชัดเจน (Quadratic Distance Roll-off):
    // ห่าง 1-3 ก้าว = ดังใกล้หู, ห่าง 15 ก้าว = เบาลงมาก, ห่าง 40-50 ก้าว = เบาแว่วอยู่ไกลลิบๆ!
    const normDist = Math.min(1.0, dist / maxDist);
    let vol = Math.pow(1.0 - normDist, 2.4) / (1.0 + dist * 0.14);

    // หากเป้าหมายอยู่ด้านหลังเรา ให้เสียงเบาลงเพื่อแยกหน้า-หลังได้ชัดเจนขึ้น
    if (forwardSteps < 0) {
        vol *= 0.68;
    }

    return {
        pan: Math.max(-1.0, Math.min(1.0, pan)),
        vol: Math.max(0.0, Math.min(1.0, vol)),
        dist: dist,
        rightSteps: rightSteps,
        forwardSteps: forwardSteps
    };
}

async function playTrackerTone3D(panValue = 0, volValue = 0.85, isStraightAhead = false, isOnSpot = false, distSteps = 0, isDeadTarget = false) {
    await ensureAudioContext();
    try {
        const now = audioCtx.currentTime;
        const osc = audioCtx.createOscillator();
        const distFilter = audioCtx.createBiquadFilter();
        const panner = audioCtx.createStereoPanner();
        const gain = audioCtx.createGain();

        panner.pan.value = Math.max(-1.0, Math.min(1.0, panValue));

        // คำนวณความดังตามระยะก้าวจริงโดยตรง (Steep Distance Attenuation):
        // 0 ก้าว = 0.75, 5 ก้าว = ~0.35, 15 ก้าว = ~0.13, 30 ก้าว = ~0.045, 50 ก้าว = ~0.016 (เบาอยู่ไกลลิบ!)
        const distFactor = 1.0 / (1.0 + Math.pow(Math.max(0, distSteps) / 5.5, 1.65));
        const targetVol = Math.max(0.004, Math.min(0.85, distFactor * masterSfxVol * 0.78));

        // กรองความถี่สูงออกเมื่ออยู่ไกล (Air Absorption): ยิ่งห่างออกไปมาก เสียงยิ่งทุ้มนุ่มเหมือนดังมาจากระยะไกลจริงๆ
        distFilter.type = "lowpass";
        const cutoffHz = Math.max(360, 6800 / (1.0 + Math.max(0, distSteps) * 0.14));
        distFilter.frequency.setValueAtTime(cutoffHz, now);

        let duration = 0.10;
        if (isDeadTarget) {
            // หากเป้าหมายที่เราแทรคตายแล้ว: เล่นเสียงโทนต่ำลดระดับลง (Dead Target Falling Tone: 420Hz -> 190Hz) แตกต่างจากตอนมีชีวิตชัดเจน!
            duration = 0.34;
            osc.type = "sawtooth";
            osc.frequency.setValueAtTime(420, now);
            osc.frequency.exponentialRampToValueAtTime(190, now + duration);
        } else if (isOnSpot) {
            duration = 0.50;
            osc.type = "sine";
            osc.frequency.setValueAtTime(880, now);
            osc.frequency.setValueAtTime(1175, now + 0.18);
        } else if (isStraightAhead) {
            // อยู่ตรงหน้าเราในแนวเส้นเล็งเป๊ะ (ซ้าย/ขวา = 0): เสียงบี๊บยาวคมชัด (0.45 วินาที)
            duration = 0.45;
            osc.type = "triangle";
            osc.frequency.setValueAtTime(980, now);
            osc.frequency.exponentialRampToValueAtTime(1120, now + duration);
        } else {
            // ยังเยื้องซ้าย/ขวา หรืออยู่ข้างหลัง: เสียงบี๊บสั้นกระชับจากตำแหน่งระยะจริงของเป้าหมาย
            duration = 0.09;
            osc.type = "sine";
            osc.frequency.setValueAtTime(620, now);
        }

        gain.gain.setValueAtTime(0.0002, now);
        gain.gain.linearRampToValueAtTime(targetVol, now + 0.012);
        gain.gain.setValueAtTime(targetVol, now + Math.max(0.02, duration - 0.025));
        gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);

        osc.connect(distFilter);
        distFilter.connect(panner);
        panner.connect(gain);
        gain.connect(masterGainNode);

        osc.onended = () => {
            try {
                osc.disconnect();
                distFilter.disconnect();
                panner.disconnect();
                gain.disconnect();
            } catch (e) {}
        };
        osc.start(now);
        osc.stop(now + duration + 0.01);
    } catch (e) {
        playSFXPanned(isDeadTarget ? "offline.ogg" : "c4_beep1.ogg", panValue, volValue, isStraightAhead ? 0.7 : 1.35);
    }
}

// ==========================================
//  LOOPING 3D REAL BEE SWARM AUDIO AT DOWNED PLAYERS (bee_swarm.ogg)
// ==========================================
const BEE_SWARM_SFX_FILE = "bee_swarm.ogg";
const BEE_SWARM_MAX_DIST = 24.0;
const activeDownedBeeLoops = new Map(); // username -> { source, filter, panner, gain, x, y, stopping }
let beeSwarmBufferPromise = null;

async function ensureBeeSwarmBuffer() {
    const soundKey = normalizeAudioKey(BEE_SWARM_SFX_FILE);
    if (!soundKey || failedAudioKeys.has(soundKey)) return null;
    if (audioCache[soundKey]) return audioCache[soundKey];
    if (beeSwarmBufferPromise) return beeSwarmBufferPromise;
    beeSwarmBufferPromise = (async () => {
        try {
            await ensureAudioContext();
            if (!audioCtx) return null;
            let arrayBuffer = await SoundStorage.getAudioArrayBuffer(soundKey);
            if (!arrayBuffer) {
                const url = getAppUrl(`/api/audio/${encodeURIComponent(BEE_SWARM_SFX_FILE)}`);
                const response = await fetch(url);
                if (!response.ok || response.status === 204) {
                    failedAudioKeys.add(soundKey);
                    return null;
                }
                const respClone = SoundStorage.isCacheSupported ? response.clone() : null;
                arrayBuffer = await response.arrayBuffer();
                SoundStorage.saveAudioArrayBuffer(soundKey, arrayBuffer.slice(0), respClone, url);
            }
            audioCache[soundKey] = await audioCtx.decodeAudioData(arrayBuffer.slice(0));
            return audioCache[soundKey];
        } catch (e) {
            return null;
        } finally {
            beeSwarmBufferPromise = null;
        }
    })();
    return beeSwarmBufferPromise;
}

function stopDownedBeeLoop(username, immediate = false) {
    const node = activeDownedBeeLoops.get(username);
    if (!node) return;
    activeDownedBeeLoops.delete(username);
    node.stopping = true;
    try {
        if (audioCtx && node.gain) {
            const now = audioCtx.currentTime;
            node.gain.gain.cancelScheduledValues(now);
            const curVal = Math.max(0.0001, node.gain.gain.value || 0.0001);
            node.gain.gain.setValueAtTime(curVal, now);
            const fadeSec = immediate ? 0.06 : 0.22;
            node.gain.gain.exponentialRampToValueAtTime(0.0001, now + fadeSec);
            try { node.source.stop(now + fadeSec + 0.02); } catch (e) {}
        } else {
            try { node.source.stop(); } catch (e) {}
        }
    } catch (e) {}
    setTimeout(() => {
        try { node.source.disconnect(); } catch (e) {}
        try { node.filter.disconnect(); } catch (e) {}
        try { node.panner.disconnect(); } catch (e) {}
        try { node.gain.disconnect(); } catch (e) {}
    }, immediate ? 120 : 300);
}

function stopAllDownedBeeLoops(immediate = false) {
    for (const uname of Array.from(activeDownedBeeLoops.keys())) {
        stopDownedBeeLoop(uname, immediate);
    }
}
window.stopAllDownedBeeLoops = stopAllDownedBeeLoops;

function computeBeeSpatialParams(tx, ty) {
    const px = playerState ? (playerState.x || 50) : 50;
    const py = playerState ? (playerState.y || 50) : 50;
    const pAngle = playerState ? (playerState.angle || 0) : 0;
    const sp = calculateSpatialPanVol(tx, ty, px, py, pAngle, BEE_SWARM_MAX_DIST);
    const baseVol = sp.vol > 0 ? Math.min(0.62, sp.vol * 0.62 * masterSfxVol) : 0.0;
    const cutoffHz = Math.max(850, Math.min(7200, 7200 / (1.0 + Math.max(0, sp.dist) * 0.18)));
    return { pan: sp.pan, vol: baseVol, dist: sp.dist, cutoffHz };
}

function syncDownedBeeSwarms() {
    const isBattlePlaying = Boolean(
        currentRoomId &&
        currentRoomId !== "command_hq" &&
        currentRoomId !== "default" &&
        currentRoomStatus === "playing" &&
        !matchSummary.round_over &&
        !matchSummary.match_over &&
        !(typeof isAnyRoundLocked === "function" && isAnyRoundLocked())
    );
    if (!isBattlePlaying || !playerState) {
        if (activeDownedBeeLoops.size > 0) {
            stopAllDownedBeeLoops(true);
        }
        return;
    }

    const downedMap = new Map();
    if (!playerState.is_spectator && (playerState.alive === false || (typeof playerState.hp === "number" && playerState.hp <= 0))) {
        const myName = playerState.username || getCurrentUsername();
        if (myName && typeof playerState.x === "number" && typeof playerState.y === "number") {
            downedMap.set(myName, { x: playerState.x, y: playerState.y });
        }
    }
    (otherPlayers || []).forEach((p) => {
        if (!p || !p.username || p.is_spectator) return;
        const isDowned = (p.alive === false || (typeof p.hp === "number" && p.hp <= 0));
        if (isDowned && typeof p.x === "number" && typeof p.y === "number") {
            downedMap.set(p.username, { x: p.x, y: p.y });
        }
    });

    // หยุดเสียงฝูงผึ้งของคนที่ฟื้น/ชุบชีวิต/ออกจากห้องแล้วทันที
    for (const uname of Array.from(activeDownedBeeLoops.keys())) {
        if (!downedMap.has(uname)) {
            stopDownedBeeLoop(uname, false);
        }
    }

    if (downedMap.size === 0) return;
    if (!audioCtx || audioCtx.state !== "running") {
        ensureBeeSwarmBuffer();
        return;
    }

    const soundKey = normalizeAudioKey(BEE_SWARM_SFX_FILE);
    const buffer = audioCache[soundKey];
    if (!buffer) {
        ensureBeeSwarmBuffer().then((buf) => {
            if (buf) syncDownedBeeSwarms();
        });
        return;
    }

    const now = audioCtx.currentTime;
    for (const [uname, pos] of downedMap.entries()) {
        const spatial = computeBeeSpatialParams(pos.x, pos.y);
        let node = activeDownedBeeLoops.get(uname);

        if (spatial.vol <= 0.002) {
            if (node) stopDownedBeeLoop(uname, false);
            continue;
        }

        if (!node) {
            try {
                const source = audioCtx.createBufferSource();
                source.buffer = buffer;
                source.loop = true;

                const filter = audioCtx.createBiquadFilter();
                filter.type = "lowpass";
                filter.frequency.setValueAtTime(spatial.cutoffHz, now);

                const panner = audioCtx.createStereoPanner();
                panner.pan.setValueAtTime(spatial.pan, now);

                const gain = audioCtx.createGain();
                gain.gain.setValueAtTime(0.0001, now);
                gain.gain.linearRampToValueAtTime(spatial.vol, now + 0.25);

                source.connect(filter);
                filter.connect(panner);
                panner.connect(gain);
                gain.connect(masterGainNode);

                const offset = buffer.duration > 1.0 ? Math.random() * buffer.duration : 0;
                source.start(now, offset);

                node = { source, filter, panner, gain, x: pos.x, y: pos.y, stopping: false };
                activeDownedBeeLoops.set(uname, node);
            } catch (e) {}
        } else if (!node.stopping) {
            node.x = pos.x;
            node.y = pos.y;
            try {
                node.panner.pan.setTargetAtTime(spatial.pan, now, 0.07);
                node.filter.frequency.setTargetAtTime(spatial.cutoffHz, now, 0.08);
                node.gain.gain.setTargetAtTime(Math.max(0.0001, spatial.vol), now, 0.08);
            } catch (e) {}
        }
    }
}
window.syncDownedBeeSwarms = syncDownedBeeSwarms;

// ==========================================
//  HQ COMMAND RADIO VOICE PLAYER (เสียงวิทยุศูนย์บัญชาการ 25% แยกฝั่ง)
// ==========================================
const HQ_RADIO_DEFAULT_VOL = 0.25;
let hqRadioQueue = [];
let hqRadioPlaying = false;
let hqRadioCurrentSource = null;
let hqRadioTimers = [];

function clearHQRadioQueue() {
    hqRadioTimers.forEach((tid) => clearTimeout(tid));
    hqRadioTimers = [];
    hqRadioQueue = [];
    if (hqRadioCurrentSource) {
        try { hqRadioCurrentSource.stop(); } catch (e) {}
        try { hqRadioCurrentSource.disconnect(); } catch (e) {}
        hqRadioCurrentSource = null;
    }
    hqRadioPlaying = false;
}
window.clearHQRadioQueue = clearHQRadioQueue;

async function _loadHQRadioBuffer(relPath) {
    if (!relPath) return null;
    const soundKey = normalizeAudioKey(relPath);
    if (!soundKey) return null;
    if (audioCache[soundKey]) return audioCache[soundKey];
    try {
        await ensureAudioContext();
        if (!audioCtx) return null;
        let arrayBuffer = await SoundStorage.getAudioArrayBuffer(soundKey);
        if (!arrayBuffer) {
            // หมายเหตุ: ไม่ encode '/' เพื่อให้ /api/audio/hq_radio/xxx.ogg ส่งผ่าน Flask <path:filename> ได้ตรง
            const safePath = relPath.split("/").map(seg => encodeURIComponent(seg)).join("/");
            const url = getAppUrl(`/api/audio/${safePath}`);
            const response = await fetch(url);
            if (!response.ok || response.status === 204) {
                return null;
            }
            const respClone = SoundStorage.isCacheSupported ? response.clone() : null;
            arrayBuffer = await response.arrayBuffer();
            if (!arrayBuffer || arrayBuffer.byteLength < 256) return null;
            SoundStorage.saveAudioArrayBuffer(soundKey, arrayBuffer.slice(0), respClone, url);
        }
        audioCache[soundKey] = await audioCtx.decodeAudioData(arrayBuffer.slice(0));
        return audioCache[soundKey];
    } catch (e) {
        return null;
    }
}

async function _drainHQRadioQueue() {
    if (hqRadioPlaying) return;
    const nextItem = hqRadioQueue.shift();
    if (!nextItem) return;
    hqRadioPlaying = true;
    try {
        await ensureAudioContext();
        if (!audioCtx || audioCtx.state !== "running") {
            hqRadioPlaying = false;
            return;
        }
        const buf = await _loadHQRadioBuffer(nextItem.sfx);
        if (!buf) {
            // หากไฟล์เสียงพูดวิทยุของคำสั่งนี้ยังไม่ได้เจน ให้เล่นเสียงวิทยุรับสัญญาณ (radio.ogg) เบาๆ ที่ 25% แทนเพื่อให้รู้ว่าวิทยุส่งออกแล้ว
            const rawVol = (typeof nextItem.vol === "number" && nextItem.vol > 0) ? nextItem.vol : HQ_RADIO_DEFAULT_VOL;
            playSFXPanned("radio.ogg", 0, Math.max(0.15, Math.min(0.35, rawVol)));
            hqRadioPlaying = false;
            if (hqRadioQueue.length > 0) {
                setTimeout(() => _drainHQRadioQueue(), 220);
            }
            return;
        }
        const src = audioCtx.createBufferSource();
        src.buffer = buf;

        const gainNode = audioCtx.createGain();
        const rawVol = (typeof nextItem.vol === "number" && nextItem.vol > 0) ? nextItem.vol : HQ_RADIO_DEFAULT_VOL;
        gainNode.gain.value = Math.max(0.05, Math.min(0.45, rawVol * masterSfxVol));

        src.connect(gainNode);
        gainNode.connect(masterGainNode);
        hqRadioCurrentSource = src;

        src.onended = () => {
            try { src.disconnect(); } catch (e) {}
            try { gainNode.disconnect(); } catch (e) {}
            if (hqRadioCurrentSource === src) hqRadioCurrentSource = null;
            hqRadioPlaying = false;
            if (hqRadioQueue.length > 0) {
                setTimeout(() => _drainHQRadioQueue(), 180);
            }
        };
        src.start(0);
    } catch (e) {
        hqRadioCurrentSource = null;
        hqRadioPlaying = false;
        if (hqRadioQueue.length > 0) _drainHQRadioQueue();
    }
}

function enqueueHQRadioVoice(d) {
    if (!d || !d.sfx) return;
    // แยกฝั่งเด็ดขาด: ได้ยินเฉพาะเสียงวิทยุของทีมตนเองเท่านั้น
    if (d.room_id && d.room_id !== currentRoomId) return;
    if (!playerState || playerState.is_spectator) return;
    if (d.team && playerState.team && d.team !== playerState.team) return;

    const pushAndPlay = () => {
        if (d.room_id && d.room_id !== currentRoomId) return;
        if (!playerState || playerState.is_spectator) return;
        if (d.team && playerState.team && d.team !== playerState.team) return;
        // จำกัดคิวสูงสุด 2 ข้อความ เพื่อไม่ให้วิทยุค้างยาวเกินสถานการณ์จริง
        if (hqRadioQueue.length >= 2) {
            hqRadioQueue.shift();
        }
        hqRadioQueue.push({
            sfx: d.sfx,
            vol: typeof d.vol === "number" ? d.vol : HQ_RADIO_DEFAULT_VOL,
            event: d.event || "",
            text: d.text || ""
        });
        _drainHQRadioQueue();
    };

    const delayMs = Math.max(0, Math.min(4000, Number(d.delay_ms) || 0));
    if (delayMs > 0) {
        const tid = setTimeout(pushAndPlay, delayMs);
        hqRadioTimers.push(tid);
    } else {
        pushAndPlay();
    }
}
window.enqueueHQRadioVoice = enqueueHQRadioVoice;

// ==========================================
//  SCREEN READER & LIVE LOG ANNOUNCEMENT
// ==========================================
const gameLog = document.getElementById("game-log");
const displayInfo = document.getElementById("display-info");
const menuContainer = document.getElementById("menu-container");
const menuTitle = document.getElementById("menu-title");
const menuList = document.getElementById("menu-list");

let zeroWidthToggle = false;
let chatBuffer = [];
let chatBufferIndex = -1;
let chatFilterIndex = -1;
let isBrowsingChatHistory = false;

let activeSendChannel = "team"; // 'global', 'map', 'team'
let chatFilterMode = "all";    // 'all', 'global', 'map', 'team', 'system'

const SEND_CHANNELS = ["global", "map", "team"];
const SEND_CHANNEL_NAMES = {
    global: "โลก (ส่งทั้งเกม)",
    map: "พื้นที่ (ส่งเฉพาะในแผนที่เดียวกัน)",
    team: "ทีม (ส่งเฉพาะเพื่อนร่วมทีม)"
};
const SEND_CHANNEL_SHORT = {
    global: "โลก",
    map: "พื้นที่",
    team: "ทีม"
};

const CHAT_FILTERS = ["all", "global", "map", "team", "system"];
const CHAT_FILTER_LABELS = {
    all: "ทั้งหมด",
    global: "โลก",
    map: "พื้นที่",
    team: "ทีม",
    system: "ระบบ"
};

function cycleSendChannel() {
    ensureAudioContext();
    let idx = SEND_CHANNELS.indexOf(activeSendChannel);
    if (idx === -1) idx = 0;
    idx = (idx + 1) % SEND_CHANNELS.length;
    activeSendChannel = SEND_CHANNELS[idx];
    playSFXPanned("radiochannel.ogg", 0, 0.85);
    announceToPlayer(`เปลี่ยนช่องส่งข้อความ: ${SEND_CHANNEL_NAMES[activeSendChannel]}`, false);
    
    // อัปเดต Label และ placeholder ในกล่องพิมพ์ข้อความ
    const labelEl = document.getElementById("chat-channel-label");
    const inputEl = document.getElementById("chat-input");
    const curShort = (typeof SEND_CHANNEL_SHORT !== "undefined" && SEND_CHANNEL_SHORT[activeSendChannel]) ? SEND_CHANNEL_SHORT[activeSendChannel] : "ทีม";
    if (labelEl) {
        labelEl.innerText = `พิมพ์ข้อความ [ช่อง: ${curShort}] (กด \\ เพื่อสลับช่อง):`;
    }
    if (inputEl) {
        inputEl.placeholder = `พิมพ์ข้อความเข้าช่อง ${curShort}...`;
    }
}
window.cycleSendChannel = cycleSendChannel;

function cycleChatFilter(direction = 1) {
    ensureAudioContext();
    let idx = CHAT_FILTERS.indexOf(chatFilterMode);
    if (idx === -1) idx = 0;
    idx = (idx + direction + CHAT_FILTERS.length) % CHAT_FILTERS.length;
    chatFilterMode = CHAT_FILTERS[idx];
    chatFilterIndex = -1;
    isBrowsingChatHistory = false;
    playSFXPanned("radiochannel.ogg", 0, 0.85);
    announceToPlayer(`ตัวกรองข้อความ: ${CHAT_FILTER_LABELS[chatFilterMode]}`, false);
}
window.cycleChatFilter = cycleChatFilter;

function pushChatMessage(entry, defaultType = "system") {
    if (!entry) return;
    let item;
    if (typeof entry === "string") {
        const clean = entry.trim().replace(/\u200B/g, '');
        if (!clean) return;
        let inferredType = defaultType;
        let formatted = clean;
        if (clean.startsWith("team ") || clean.startsWith("ทีม ")) {
            inferredType = "team";
        } else if (clean.startsWith("โลก ")) {
            inferredType = "global";
        } else if (clean.startsWith("พื้นที่ ")) {
            inferredType = "map";
        } else if (clean.startsWith("ระบบ: ") || clean.startsWith("ระบบ ")) {
            inferredType = "system";
        } else {
            if (!clean.includes(":")) {
                formatted = `ระบบ: ${clean}`;
            }
        }
        item = {
            id: Date.now() + Math.random(),
            type: inferredType,
            text: formatted,
            time: new Date().toLocaleTimeString('th-TH', { hour: '2-digit', minute: '2-digit' })
        };
    } else {
        item = {
            id: entry.id || (Date.now() + Math.random()),
            type: entry.type || entry.channel || defaultType,
            text: entry.text || entry.formatted || `${entry.type} ${entry.sender}: ${entry.message}`,
            time: entry.time || ""
        };
    }

    if (chatBuffer.length > 0 && chatBuffer[chatBuffer.length - 1].text === item.text) {
        return;
    }

    chatBuffer.push(item);
    if (chatBuffer.length > 5000) {
        chatBuffer.shift();
    }
    if (!isBrowsingChatHistory) {
        chatFilterIndex = -1;
    }
}

function getFilteredChatBuffer() {
    if (!chatBuffer || chatBuffer.length === 0) return [];
    if (chatFilterMode === "all") {
        return chatBuffer;
    }
    return chatBuffer.filter(item => item.type === chatFilterMode);
}

function navigateFilteredChat(direction, isExtreme = false) {
    const filtered = getFilteredChatBuffer();
    const curFilterName = CHAT_FILTER_LABELS[chatFilterMode] || chatFilterMode;

    if (filtered.length === 0) {
        announceToPlayer(`ไม่มีข้อความในหมวดหมู่ ${curFilterName}`, false);
        return;
    }

    if (direction < 0) {
        // ย้อนหลัง (ปุ่ม , หรือ <)
        if (isExtreme) {
            chatFilterIndex = 0;
            isBrowsingChatHistory = true;
            announceChatNav(filtered[0].text);
        } else if (chatFilterIndex === -1) {
            chatFilterIndex = Math.max(0, filtered.length - 2);
            isBrowsingChatHistory = true;
            announceChatNav(filtered[chatFilterIndex].text);
        } else if (chatFilterIndex > 0) {
            chatFilterIndex--;
            isBrowsingChatHistory = true;
            announceChatNav(filtered[chatFilterIndex].text);
        } else {
            announceChatNav(filtered[0].text);
        }
    } else {
        // ถัดไป (ปุ่ม . หรือ >)
        if (isExtreme) {
            chatFilterIndex = filtered.length - 1;
            isBrowsingChatHistory = false;
            announceChatNav(filtered[chatFilterIndex].text);
        } else if (chatFilterIndex === -1 || chatFilterIndex >= filtered.length - 1) {
            chatFilterIndex = filtered.length - 1;
            isBrowsingChatHistory = false;
            announceChatNav(filtered[chatFilterIndex].text);
        } else {
            chatFilterIndex++;
            if (chatFilterIndex >= filtered.length - 1) {
                isBrowsingChatHistory = false;
            }
            announceChatNav(filtered[chatFilterIndex].text);
        }
    }
}

function announceChatNav(text) {
    if (!text) return;
    const clean = String(text).trim().replace(/\u200B/g, '');
    if (!clean) return;
    pushToDualAriaLive(clean);
}

let srLiveSlotToggle = false;
let srLiveTimer = null;
let blindBuiltInTTSEnabled = false;
try {
    blindBuiltInTTSEnabled = (localStorage.getItem("pk_blind_tts") === "1");
} catch (e) {}

function updateBlindTTSToggleUI() {
    const btn = document.getElementById("blind-tts-toggle-btn");
    if (!btn) return;
    btn.classList.toggle("active", blindBuiltInTTSEnabled);
    btn.textContent = blindBuiltInTTSEnabled
        ? "🔊 เสียงอ่านในตัว (TTS): เปิดอยู่ (แตะเพื่อปิด)"
        : "🔊 เสียงอ่านในตัว (TTS): ปิดอยู่ (แตะเปิดหาก Screen Reader ไม่อ่าน)";
}

function speakBuiltInThaiTTS(text) {
    if (!blindBuiltInTTSEnabled || !text) return;
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
        window.speechSynthesis.cancel();
        const u = new SpeechSynthesisUtterance(text);
        u.lang = "th-TH";
        u.rate = 1.15;
        u.pitch = 1.0;
        u.volume = 1.0;
        window.speechSynthesis.speak(u);
    } catch (e) {}
}

function toggleBlindBuiltInTTS() {
    blindBuiltInTTSEnabled = !blindBuiltInTTSEnabled;
    try {
        localStorage.setItem("pk_blind_tts", blindBuiltInTTSEnabled ? "1" : "0");
    } catch (e) {}
    updateBlindTTSToggleUI();
    vibrateHaptic(22);
    const msg = blindBuiltInTTSEnabled
        ? "เปิดเสียงอ่านภาษาไทยในตัวแล้ว"
        : "ปิดเสียงอ่านภาษาไทยในตัวแล้ว กลับไปใช้ Screen Reader ของเครื่อง";
    if (!blindBuiltInTTSEnabled && typeof window !== "undefined" && "speechSynthesis" in window) {
        try { window.speechSynthesis.cancel(); } catch (e) {}
    }
    announceToPlayer(msg, false);
}
window.toggleBlindBuiltInTTS = toggleBlindBuiltInTTS;

function pushToDualAriaLive(cleanText) {
    if (!cleanText) return;
    zeroWidthToggle = !zeroWidthToggle;
    const visualMsg = zeroWidthToggle ? (cleanText + "\u200B") : cleanText;
    if (gameLog) {
        gameLog.innerText = visualMsg;
    }

    const liveA = document.getElementById("sr-live-a");
    const liveB = document.getElementById("sr-live-b");
    if (liveA && liveB) {
        srLiveSlotToggle = !srLiveSlotToggle;
        const activeEl = srLiveSlotToggle ? liveA : liveB;
        const idleEl = srLiveSlotToggle ? liveB : liveA;
        idleEl.textContent = "";
        activeEl.textContent = "";
        if (srLiveTimer) clearTimeout(srLiveTimer);
        srLiveTimer = setTimeout(() => {
            activeEl.textContent = cleanText;
        }, 20);
    }
    speakBuiltInThaiTTS(cleanText);
}

function announceToScreenReaderOnly(text) {
    if (!text) return;
    let clean = String(text).trim().replace(/\u200B/g, '');
    if (!clean) return;
    pushToDualAriaLive(clean);
}

let lastAnnouncedMsg = "";
let lastAnnouncedTime = 0;

function announceToPlayer(text, recordHistory = false) {
    if (!text) return;
    let clean = String(text).trim().replace(/\u200B/g, '');
    if (!clean) return;
    let now = Date.now();
    // ป้องกัน Screen Reader อ่านข้อความซ้ำซ้อนกันติดๆ ภายใน 600ms ตาม dH_game.js
    if (clean === lastAnnouncedMsg && (now - lastAnnouncedTime < 600)) {
        return;
    }
    lastAnnouncedMsg = clean;
    lastAnnouncedTime = now;

    if (recordHistory) {
        pushChatMessage(clean);
    }
    pushToDualAriaLive(clean);
}

function getDirectionName(angle) {
    let a = ((parseInt(angle, 10) || 0) % 360 + 360) % 360;
    const mapping = {
        0: "ทิศเหนือ",
        45: "ทิศตะวันออกเฉียงเหนือ",
        90: "ทิศตะวันออก",
        135: "ทิศตะวันออกเฉียงใต้",
        180: "ทิศใต้",
        225: "ทิศตะวันตกเฉียงใต้",
        270: "ทิศตะวันตก",
        315: "ทิศตะวันตกเฉียงเหนือ"
    };
    return mapping[a] || `${a} องศา`;
}

function getDirectionDelta(angle) {
    let a = ((parseInt(angle, 10) || 0) % 360 + 360) % 360;
    if (a === 0) return { dx: 0, dy: 1 };
    if (a === 90) return { dx: 1, dy: 0 };
    if (a === 180) return { dx: 0, dy: -1 };
    if (a === 270) return { dx: -1, dy: 0 };
    return { dx: 0, dy: 1 };
}

// ==========================================
//  GAME STATE & MULTIPLAYER SYNC
// ==========================================
let playerState = {
    username: window.MY_USERNAME || "ทหาร",
    team: "alpha",
    team_name: "หน่วยรบพิเศษ (สัญลักษณ์ สีเขียว)",
    alive: true,
    x: 6,
    y: 4,
    z: 0,
    angle: 0,
    level: 1,
    exp: 0,
    max_exp: 100,
    hp: 1000,
    max_hp: 1000,
    current_slot: "1",
    slots: {},
    is_reloading: false
};

let currentTileDesc = "ลานคอนกรีตฐานปฏิบัติการลับ";
let currentTileWhere = "where";
let mapGridCache = [];
let mapGridLookup = new Map();
let otherPlayers = [];
let worldTargets = [];
let groundItems = [];
let mapLandmarks = [];
let armoryCatalog = [];
window.playerState = playerState;
window.otherPlayers = otherPlayers;
window.worldTargets = worldTargets;
window.groundItems = groundItems;
function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

let matchSummary = {
    round_num: 1,
    max_rounds: 5,
    alpha_wins: 0,
    bravo_wins: 0,
    alpha_alive: 1,
    alpha_total: 1,
    bravo_alive: 0,
    bravo_total: 0,
    round_over: false,
    match_over: false,
    next_round_at: 0,
    round_remaining_sec: 0
};

// ระบบล็อกการกระทำช่วงพักรอบ 60 วินาที และจบแมตช์ 5/5 รอบ
let roundLockoutUntilMs = 0;
let lastRoundLockoutToneTs = 0;
const activeTouchCleanupFns = new Set();

function isBattleRoom() {
    return Boolean(currentRoomId && currentRoomId !== "command_hq" && currentRoomId !== "default");
}

function isRoundIntermissionLocked() {
    return isBattleRoom() && Boolean(matchSummary && matchSummary.round_over && !matchSummary.match_over);
}

function isMatchOverLocked() {
    return isBattleRoom() && Boolean(matchSummary && matchSummary.match_over);
}

function isAnyRoundLocked() {
    return isRoundIntermissionLocked() || isMatchOverLocked();
}

function getRoundRemainingSec() {
    const now = Date.now();
    if (roundLockoutUntilMs > now) {
        return Math.max(1, Math.ceil((roundLockoutUntilMs - now) / 1000));
    }
    if (matchSummary && typeof matchSummary.round_remaining_sec === "number" && matchSummary.round_remaining_sec > 0) {
        return Math.max(1, Math.ceil(matchSummary.round_remaining_sec));
    }
    if (matchSummary && typeof matchSummary.next_round_at === "number" && matchSummary.next_round_at > 0) {
        return Math.max(1, Math.ceil(matchSummary.next_round_at - now / 1000));
    }
    return 1;
}

function getRoundLockoutMessage() {
    const aWins = (matchSummary && matchSummary.alpha_wins !== undefined) ? matchSummary.alpha_wins : 0;
    const bWins = (matchSummary && matchSummary.bravo_wins !== undefined) ? matchSummary.bravo_wins : 0;
    if (isMatchOverLocked()) {
        return `จบการแข่งขัน 5/5 รอบแล้ว สกอร์ ทหาร ${aWins} ผู้ก่อการร้าย ${bWins} : กด 1 เพื่อเริ่มแมตช์ใหม่ กด 2 กลับห้องจัดทีม หรือ กด 3 กลับศูนย์บัญชาการ`;
    }
    const remSec = getRoundRemainingSec();
    return `ทหาร ${aWins} ผู้ก่อการร้าย ${bWins} : โปรดรอกำลังเริ่มรอบถัดไปในอีก ${remSec} วินาที`;
}

function stopAllTouchAndAutoLoops() {
    spaceHeld = false;
    stopAutoFireLoop();
    activeTouchCleanupFns.forEach((fn) => {
        try { fn(); } catch (e) {}
    });
}

function notifyRoundLockout(customMsg = null) {
    stopAllTouchAndAutoLoops();
    const now = Date.now();
    if (now - lastRoundLockoutToneTs > 350) {
        lastRoundLockoutToneTs = now;
        playSFXPanned("error_beep.ogg", 0, 0.8);
    }
    announceToPlayer(customMsg || getRoundLockoutMessage(), false);
}

let lastVictoryAnnouncedKey = "";

function getVictoryEventKey(d, isMatchOver = false) {
    const rNum = (d && d.round_num !== undefined) ? d.round_num : (matchSummary.round_num || 1);
    const aW = (d && d.alpha_wins !== undefined) ? d.alpha_wins : (matchSummary.alpha_wins || 0);
    const bW = (d && d.bravo_wins !== undefined) ? d.bravo_wins : (matchSummary.bravo_wins || 0);
    return `${currentRoomId || "hq"}_r${rNum}_a${aW}_b${bW}_${isMatchOver ? "M" : "R"}`;
}

function syncRoundLockoutFromPayload(payload, options = {}) {
    if (!payload || typeof payload !== "object") return;
    const prevRoundOver = Boolean(matchSummary && matchSummary.round_over);
    const prevMatchOver = Boolean(matchSummary && matchSummary.match_over);

    if (payload.round_num !== undefined) matchSummary.round_num = payload.round_num;
    if (payload.max_rounds !== undefined) matchSummary.max_rounds = payload.max_rounds;
    if (payload.alpha_wins !== undefined) matchSummary.alpha_wins = payload.alpha_wins;
    if (payload.bravo_wins !== undefined) matchSummary.bravo_wins = payload.bravo_wins;
    if (payload.alpha_alive !== undefined) matchSummary.alpha_alive = payload.alpha_alive;
    if (payload.alpha_total !== undefined) matchSummary.alpha_total = payload.alpha_total;
    if (payload.bravo_alive !== undefined) matchSummary.bravo_alive = payload.bravo_alive;
    if (payload.bravo_total !== undefined) matchSummary.bravo_total = payload.bravo_total;
    if (payload.winner_team !== undefined) matchSummary.winner_team = payload.winner_team;
    if (payload.winner_team_name) matchSummary.winner_team_name = payload.winner_team_name;
    if (payload.last_victory_msg) matchSummary.last_victory_msg = payload.last_victory_msg;

    const isMatchOverFlag = payload.match_over !== undefined
        ? Boolean(payload.match_over)
        : (payload.is_match_over !== undefined ? Boolean(payload.is_match_over) : Boolean(matchSummary.match_over));
    const isRoundOverFlag = payload.round_over !== undefined
        ? Boolean(payload.round_over)
        : (options.forceRoundOver !== undefined ? Boolean(options.forceRoundOver) : Boolean(matchSummary.round_over));

    matchSummary.match_over = isMatchOverFlag;
    matchSummary.round_over = isRoundOverFlag || isMatchOverFlag;

    if (typeof payload.next_round_at === "number") {
        matchSummary.next_round_at = payload.next_round_at;
    }
    if (typeof payload.round_remaining_sec === "number") {
        matchSummary.round_remaining_sec = payload.round_remaining_sec;
    }

    if (!isBattleRoom() || (!matchSummary.round_over && !matchSummary.match_over)) {
        matchSummary.round_over = false;
        matchSummary.match_over = false;
        matchSummary.round_remaining_sec = 0;
        matchSummary.next_round_at = 0;
        roundLockoutUntilMs = 0;
        if (prevRoundOver || prevMatchOver) {
            hideRoundTransitionBanner();
        }
        return;
    }

    if (matchSummary.round_over && !matchSummary.match_over) {
        stopAllTouchAndAutoLoops();
        let targetUntil = 0;
        if (typeof payload.round_remaining_sec === "number" && payload.round_remaining_sec > 0) {
            targetUntil = Date.now() + Math.ceil(payload.round_remaining_sec) * 1000;
        } else if (typeof payload.next_round_at === "number" && payload.next_round_at > 0) {
            targetUntil = Math.max(Date.now() + 1000, Math.ceil(payload.next_round_at * 1000));
        } else if (roundLockoutUntilMs <= Date.now()) {
            targetUntil = Date.now() + 30000;
        }

        if (targetUntil > 0 && (roundLockoutUntilMs === 0 || Math.abs(targetUntil - roundLockoutUntilMs) > 1500)) {
            roundLockoutUntilMs = targetUntil;
        }

        if (options.ensureBanner) {
            const banner = document.getElementById("round-transition-banner");
            const justEndedLive = !prevRoundOver && !options.isInitialLoad;
            const shouldSilence = options.silentAudio === true && !justEndedLive;
            if (!banner || banner.style.display === "none") {
                showRoundTransitionBanner({
                    round_num: matchSummary.round_num,
                    max_rounds: matchSummary.max_rounds,
                    alpha_wins: matchSummary.alpha_wins,
                    bravo_wins: matchSummary.bravo_wins,
                    winner_team: payload.winner_team || matchSummary.winner_team || "",
                    winner_team_name: payload.winner_team_name || matchSummary.winner_team_name || "",
                    msg: payload.msg || payload.last_victory_msg || matchSummary.last_victory_msg || "",
                    round_remaining_sec: getRoundRemainingSec(),
                    next_round_at: matchSummary.next_round_at
                }, { silentAudio: shouldSilence });
            }
        }
    } else if (matchSummary.match_over) {
        stopAllTouchAndAutoLoops();
        roundLockoutUntilMs = 0;
        hideRoundTransitionBanner();
        if (options.ensureBanner && !isVictoryModalOpen()) {
            const justEndedLive = !prevMatchOver && !options.isInitialLoad;
            showMatchSummaryModal({
                round_num: matchSummary.round_num,
                max_rounds: matchSummary.max_rounds,
                alpha_wins: matchSummary.alpha_wins,
                bravo_wins: matchSummary.bravo_wins,
                match_winner: payload.match_winner || matchSummary.match_winner || "",
                msg: payload.msg || payload.last_victory_msg || matchSummary.last_victory_msg || ""
            }, { silentAudio: options.silentAudio === true && !justEndedLive });
        }
    }
}

function isFirstTimeSetupOpen() {
    const modal = document.getElementById("first-time-setup-modal");
    return Boolean(modal && modal.style.display !== "none" && modal.style.display !== "");
}

function isVictoryModalOpen() {
    const modal = document.getElementById("victory-modal");
    return Boolean(modal && modal.style.display !== "none" && modal.style.display !== "");
}

function isChatFormOpen() {
    const formBox = document.getElementById("chat-form-container");
    return Boolean(formBox && formBox.style.display !== "none" && formBox.style.display !== "");
}

let sightedBtKbdEnabled = false;

function activateSightedBluetoothKeyboard() {
    ensureAudioContext();
    sightedBtKbdEnabled = !sightedBtKbdEnabled;
    const btn = document.getElementById("sighted-kbd-btn");
    const inp = document.getElementById("sighted-bt-kbd-input");
    if (btn) {
        btn.classList.toggle("active", sightedBtKbdEnabled);
        btn.textContent = sightedBtKbdEnabled ? "⌨️ คีย์บอร์ด: เปิด" : "⌨️ คีย์บอร์ด";
    }
    if (sightedBtKbdEnabled && inp) {
        try {
            inp.focus({ preventScroll: true });
        } catch (e) {
            try { inp.focus(); } catch (err) {}
        }
        announceToPlayer("เปิดโหมดรับแป้นพิมพ์บลูทูธแล้ว ใช้ลูกศรหรือ WASD เดิน, Q/E หัน, Space ยิง, R รีโหลด, M ถุงเลือด, Enter เปิดเมนู", false);
    } else if (inp && document.activeElement === inp) {
        try { inp.blur(); } catch (e) {}
        announceToPlayer("ปิดโหมดล็อกแป้นพิมพ์บลูทูธแล้ว (ยังใช้แป้นพิมพ์ปกติและสัมผัสหน้าจอได้)", false);
    }
}
window.activateSightedBluetoothKeyboard = activateSightedBluetoothKeyboard;

function toggleSightedExtraTools() {
    const box = document.getElementById("sighted-extra-tools");
    const btn = document.getElementById("sighted-more-tools-btn");
    if (!box) return;
    const isOpen = box.classList.toggle("open");
    if (btn) {
        btn.classList.toggle("active", isOpen);
        btn.textContent = isOpen ? "✖ ปิดแถบ" : "⚙️ เพิ่มเติม";
    }
}
window.toggleSightedExtraTools = toggleSightedExtraTools;

function focusGameStage(force = false) {
    if (!force && currentUIMode !== "desktop" && currentUIMode !== "blind_mobile" && !(currentUIMode === "sighted_mobile" && sightedBtKbdEnabled)) return;
    if (isFirstTimeSetupOpen() || isVictoryModalOpen() || isChatFormOpen() || currentMode === "chat") {
        return;
    }
    if (currentUIMode === "blind_mobile") {
        // ในโหมดคนตาบอดบนโทรศัพท์ ให้โฟกัสที่ช่องรับคีย์บอร์ดบลูทูธ (#blind-bt-kbd-input)
        // เพื่อบังคับให้ iOS VoiceOver QuickNav และ Android TalkBack ส่งปุ่มลูกศรและตัวอักษรทุกปุ่มเข้าเกมโดยตรง
        const btInput = document.getElementById("blind-bt-kbd-input");
        if (btInput && btInput.offsetParent !== null) {
            try {
                if (document.activeElement !== btInput) {
                    btInput.focus({ preventScroll: true });
                }
            } catch (e) {
                try { btInput.focus(); } catch (err) {}
            }
            return;
        }
    }
    if (currentUIMode === "sighted_mobile" && sightedBtKbdEnabled) {
        const sBtInput = document.getElementById("sighted-bt-kbd-input");
        if (sBtInput) {
            try {
                if (document.activeElement !== sBtInput) {
                    sBtInput.focus({ preventScroll: true });
                }
            } catch (e) {
                try { sBtInput.focus(); } catch (err) {}
            }
            return;
        }
    }
    if (currentMode === "menu") return;
    const anchor = document.getElementById("sr-focus-anchor");
    if (!anchor) return;
    try {
        if (document.activeElement !== anchor) {
            anchor.focus({ preventScroll: true });
        }
    } catch (e) {
        try { anchor.focus(); } catch (err) {}
    }
}
window.focusGameStage = focusGameStage;
window.isRoundIntermissionLocked = isRoundIntermissionLocked;
window.getRoundLockoutMessage = getRoundLockoutMessage;

// ระบบติดตามเป้าหมาย (Tracking System: I = ไอเทม, P = คน, V = สถานที่, D = เช็คระยะทางพร้อมเสียงบี๊บที่ตำแหน่งเป้าหมาย)
let trackedTarget = null;
let enemyBeaconInterval = null;

let currentMode = "map"; // "map" | "menu" | "chat"
let activeMenu = [];
let menuIndex = 0;

let spaceHeld = false;
let autoFireInterval = null;
let reloadTimer = null;
let lastStepTime = 0;
let inFlightMoves = 0;
let moveSeq = 0;
let lastAckMoveSeq = 0;
let lastWallHitTime = 0;

const _initUrlParams = new URLSearchParams(window.location.search);
const _urlRoomId = (_initUrlParams.get("room_id") || "").trim();
const _urlUsername = (_initUrlParams.get("username") || "").trim();
const _urlRoomClosed = _initUrlParams.get("room_closed") === "1";

if (_urlRoomClosed) {
    try { localStorage.removeItem("pk_current_room_id"); } catch (e) {}
}
if (_urlUsername) {
    window.MY_USERNAME = _urlUsername;
    if (playerState) playerState.username = _urlUsername;
}

let currentRoomId = (function resolveInitialRoomId() {
    if (_urlRoomId) return _urlRoomId;
    if (window.ROOM_ID && window.ROOM_ID !== "command_hq" && window.ROOM_ID !== "default") {
        return window.ROOM_ID;
    }
    if (!_urlRoomClosed) {
        try {
            const saved = localStorage.getItem("pk_current_room_id");
            if (saved && saved !== "command_hq" && saved !== "default") {
                return saved;
            }
        } catch (e) {}
    }
    return window.ROOM_ID || "command_hq";
})();
window.ROOM_ID = currentRoomId;

function getCurrentUsername() {
    if (_urlUsername) return _urlUsername;
    if (playerState && playerState.username && playerState.username !== "ทหาร") {
        return playerState.username;
    }
    if (window.MY_USERNAME && window.MY_USERNAME !== "ทหาร") {
        return window.MY_USERNAME;
    }
    try {
        const saved = localStorage.getItem("pk_soldier_name");
        if (saved && saved.trim()) return saved.trim();
    } catch (e) {}
    return (playerState && playerState.username) || window.MY_USERNAME || "";
}
let currentUsername = getCurrentUsername();
let currentRoomStatus = (currentRoomId === "command_hq" || currentRoomId === "default") ? "command_hq" : "playing";
let currentRoomCreator = "ระบบ";
let isRoomCreator = false;
let wasSocketDisconnected = false;
let isPageUnloading = false;
let lastMatchStartTs = 0;

window.addEventListener("beforeunload", () => {
    isPageUnloading = true;
});

const socket = io({
    query: {
        room_id: currentRoomId,
        username: getCurrentUsername()
    },
    reconnection: true,
    reconnectionAttempts: Infinity,
    reconnectionDelay: 800,
    reconnectionDelayMax: 4000
});

function updateSocketQuery() {
    try {
        if (socket && socket.io && socket.io.opts) {
            socket.io.opts.query = {
                room_id: currentRoomId,
                username: getCurrentUsername()
            };
        }
    } catch (e) {}
}

function syncSocketRoomNow() {
    updateSocketQuery();
    const uname = getCurrentUsername();
    if (socket && socket.connected && uname) {
        socket.emit("sync_room", {
            room_id: currentRoomId,
            username: uname
        });
    }
}

async function refreshStateAfterReconnect() {
    const uname = getCurrentUsername();
    if (!uname) return;
    try {
        const resp = await fetch(getAppUrl("/api/init_state?room_id=" + encodeURIComponent(currentRoomId) + "&username=" + encodeURIComponent(uname)));
        const d = await resp.json();
        if (d.status !== "success") return;

        if (d.room_closed) {
            try { localStorage.removeItem("pk_current_room_id"); } catch (e) {}
            currentRoomId = "command_hq";
            window.ROOM_ID = "command_hq";
            if (window.history && window.history.replaceState) {
                window.history.replaceState({ room_id: "command_hq" }, "", "/");
            }
            announceToPlayer("ห้องสมรภูมิเดิมสิ้นสุดลงแล้ว กำลังพาคุณกลับสู่ห้องบัญชาการทหาร");
            await initGameWorld("command_hq");
            return;
        }

        const prevStatus = currentRoomStatus;
        playerState = d.player;
        window.playerState = playerState;
        currentUsername = playerState.username;
        currentRoomStatus = d.room_status || currentRoomStatus;
        currentRoomCreator = d.creator || currentRoomCreator;
        isRoomCreator = Boolean(playerState.username === currentRoomCreator || !currentRoomCreator);
        otherPlayers = d.other_players || [];
        window.otherPlayers = otherPlayers;
        worldTargets = d.targets || [];
        window.worldTargets = worldTargets;
        groundItems = d.ground_items || [];
        window.groundItems = groundItems;
        if (d.match) {
            matchSummary = Object.assign({}, matchSummary, d.match);
            if (d.team_orders) {
                currentTeamOrders = Object.assign({}, currentTeamOrders, d.team_orders);
            }
            syncRoundLockoutFromPayload(d.match, { ensureBanner: true, silentAudio: true, isInitialLoad: true });
        }
        if (d.tile) {
            currentTileDesc = d.tile.description;
            currentTileWhere = d.tile.where;
        }
        setUnconsciousAudioEffect(playerState.alive === false);
        if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.resetMapState === "function") {
            window.Tactical3DRenderer.resetMapState(playerState.x, playerState.y, playerState.angle);
        }
        updateWaitingBanner(d.room_name);
        updateHUD();
        drawRadarCanvas();
        syncSocketRoomNow();

        if (prevStatus === "waiting" && currentRoomStatus === "playing") {
            hideRoundTransitionBanner();
            hideVictoryModal();
            closeMenu(true);
            playSFXPanned("round_start.wav", 0, 1.0);
            announceToPlayer("เจ้าของห้องเริ่มการรบแล้ว! สมาชิกทุกคนเข้าประจำตำแหน่ง!");
            focusGameStage();
        }
    } catch (e) {
        console.error("Reconnect state refresh failed:", e);
    }
}

socket.on("connect", () => {
    syncSocketRoomNow();
    if (wasSocketDisconnected) {
        wasSocketDisconnected = false;
        playSFXPanned("player_reconnected.wav", 0, 1.0);
        const msg = "เชื่อมต่อสัญญาณกลับเข้าสู่สมรภูมิสำเร็จ! กำลังซิงค์สถานะล่าสุด...";
        pushChatMessage({ type: "system", text: msg });
        announceToPlayer(msg, false);
        refreshStateAfterReconnect();
    }
});

socket.on("disconnect", (reason) => {
    if (isPageUnloading) return;
    wasSocketDisconnected = true;
    playSFXPanned("player_disconnected.wav", 0, 0.9);
    const msg = "สัญญาณอินเทอร์เน็ตขาดหาย กำลังพยายามเชื่อมต่อกลับเข้าสู่ห้องเดิมอัตโนมัติ...";
    pushChatMessage({ type: "system", text: msg });
    announceToPlayer(msg, false);
});

socket.on("room_not_found", (d) => {
    try { localStorage.removeItem("pk_current_room_id"); } catch (e) {}
    if (currentRoomId !== "command_hq") {
        announceToPlayer("ห้องสมรภูมินี้ปิดไปแล้ว กำลังพากลับสู่ห้องบัญชาการทหาร");
        switchMapRoom("command_hq");
    }
});

socket.on("heartbeat_ack", (d) => {
    if (!d || (d.room_id && d.room_id !== currentRoomId)) return;
    if (d.round_over !== undefined || d.match_over !== undefined || d.round_remaining_sec !== undefined) {
        syncRoundLockoutFromPayload(d, { ensureBanner: true, silentAudio: true });
    }
    if (d.team && (d.team === "alpha" || d.team === "bravo") && playerState && !playerState.is_spectator) {
        if (playerState.team !== d.team) {
            playerState.team = d.team;
            if (d.team_name) playerState.team_name = d.team_name;
            updateHUD();
        }
    }
    if (d.room_status && d.room_status !== currentRoomStatus) {
        const prevStatus = currentRoomStatus;
        currentRoomStatus = d.room_status;
        updateWaitingBanner();
        if (prevStatus === "waiting" && currentRoomStatus === "playing") {
            hideRoundTransitionBanner();
            hideVictoryModal();
            closeMenu();
            if (Date.now() - lastMatchStartTs > 1500) {
                lastMatchStartTs = Date.now();
                playSFXPanned("round_start.wav", 0, 1.0);
                announceToPlayer("เจ้าของห้องเริ่มการรบแล้ว! สมาชิกทุกคนเข้าประจำตำแหน่ง!");
            }
            refreshStateAfterReconnect();
        }
    }
});

async function initGameWorld(overrideRoomId) {
    if (overrideRoomId) {
        currentRoomId = overrideRoomId;
        window.ROOM_ID = overrideRoomId;
    }
    const uname = getCurrentUsername();
    currentUsername = uname;
    updateSocketQuery();
    try {
        const resp = await fetch(getAppUrl("/api/init_state?room_id=" + encodeURIComponent(currentRoomId) + "&username=" + encodeURIComponent(uname)));
        const d = await resp.json();
        if (d.status === "success") {
            if (d.room_closed) {
                try { localStorage.removeItem("pk_current_room_id"); } catch (e) {}
                currentRoomId = "command_hq";
                window.ROOM_ID = "command_hq";
            } else if (d.room_id) {
                currentRoomId = d.room_id;
                window.ROOM_ID = d.room_id;
            }
            playerState = d.player;
            window.playerState = playerState;
            currentUsername = playerState.username;
            window.MY_USERNAME = playerState.username;
            try {
                if (!_urlUsername && localStorage.getItem("pk_profile_configured") === "1") {
                    localStorage.setItem("pk_soldier_name", playerState.username);
                }
                if (currentRoomId === "command_hq" || currentRoomId === "default") {
                    localStorage.removeItem("pk_current_room_id");
                } else {
                    localStorage.setItem("pk_current_room_id", currentRoomId);
                }
            } catch (e) {}

            // อัปเดต URL เพื่อให้ผู้เล่นกด F5 แล้วกลับมาที่ห้องเดิมและตัวละครเดิมเสมอ
            if (window.history && window.history.replaceState) {
                if (currentRoomId !== "command_hq" && currentRoomId !== "default") {
                    const syncUrl = `/game?room_id=${encodeURIComponent(currentRoomId)}&username=${encodeURIComponent(playerState.username)}`;
                    window.history.replaceState({ room_id: currentRoomId }, "", syncUrl);
                } else if (d.room_closed) {
                    window.history.replaceState({ room_id: "command_hq" }, "", "/");
                }
            }
            syncSocketRoomNow();
            inFlightMoves = 0;
            currentRoomStatus = d.room_status || (currentRoomId === "command_hq" ? "command_hq" : "playing");
            currentRoomCreator = d.creator || "ระบบ";
            isRoomCreator = Boolean(playerState.username === currentRoomCreator || !currentRoomCreator);
            if (d.tile) {
                currentTileDesc = d.tile.description;
                currentTileWhere = d.tile.where;
                if (d.tile.ambient) ambientSystem.play(d.tile.ambient);
            }
            mapGridCache = d.map_grid || [];
            mapGridLookup.clear();
            mapGridCache.forEach(t => mapGridLookup.set(`${t.x},${t.y}`, t));
            otherPlayers = d.other_players || [];
            window.otherPlayers = otherPlayers;
            worldTargets = d.targets || [];
            window.worldTargets = worldTargets;
            groundItems = d.ground_items || [];
            window.groundItems = groundItems;
            mapLandmarks = d.landmarks || [];
            armoryCatalog = d.armory_catalog || [];
            if (d.match) {
                matchSummary = Object.assign({}, matchSummary, d.match);
                if (d.team_orders) {
                    currentTeamOrders = Object.assign({}, currentTeamOrders, d.team_orders);
                }
                if (d.team_leaders) {
                    currentTeamLeaders = Object.assign({}, currentTeamLeaders, d.team_leaders);
                }
                syncRoundLockoutFromPayload(d.match, { ensureBanner: true, silentAudio: true });
            } else {
                if (d.team_leaders) {
                    currentTeamLeaders = Object.assign({}, currentTeamLeaders, d.team_leaders);
                }
                syncRoundLockoutFromPayload({ round_over: false, match_over: false, round_remaining_sec: 0, next_round_at: 0 });
            }

            preloadWeaponAudio();
            setUnconsciousAudioEffect(playerState.alive === false);
            if (!playerState.is_spectator) {
                startEnemyBeaconLoop();
            }
            if (window.Tactical3DRenderer) {
                window.Tactical3DRenderer.init();
                if (typeof window.Tactical3DRenderer.resetMapState === "function") {
                    window.Tactical3DRenderer.resetMapState(playerState.x, playerState.y, playerState.angle);
                }
                window.Tactical3DRenderer.buildMapFromGrid(mapGridCache, true);
            }
            updateHUD();
            drawRadarCanvas();
            updateWaitingBanner(d.room_name);

            if (isFirstTimeSetupOpen()) {
                return;
            }

            if (isBattleRoom() && matchSummary.match_over && !isVictoryModalOpen()) {
                showMatchSummaryModal(matchSummary);
                return;
            }

            if (playerState.is_spectator) {
                spectatorViewState.mode = "free";
                spectatorViewState.followTarget = null;
                spectatorViewState.x = 50;
                spectatorViewState.y = 50;
                spectatorViewState.angle = 0;
                spectatorViewState.lastAction = null;
                spectatorViewState.lastClashAnnounceTs = 0;
                syncSpectatorPose();
                const specBanner = document.getElementById("spectator-banner");
                if (specBanner) specBanner.style.display = "block";
                const sightedControls = document.getElementById("sighted-mobile-controls");
                if (sightedControls) sightedControls.style.display = "none";
                if (currentUIMode !== "blind_mobile") {
                    const blindPanel = document.getElementById("blind-mobile-panel");
                    if (blindPanel) blindPanel.style.display = "none";
                }
                if (typeof updateSpectatorBroadcastHUD === "function") updateSpectatorBroadcastHUD();
                playSFXPanned("welcome back.ogg", 0, 0.75);
                announceToPlayer(
                    `เข้าสู่โหมดผู้ชมสมรภูมิ ที่จุดศูนย์กลาง (50, 50) กด Enter เปิดเมนูเลือกติดตามผู้เล่นและมุมกล้อง กดลูกศรแพนกล้องไปตามพิกัดแบบไม่มีเสียงเดิน กด Q หรือ E หันทิศทาง กด 1 ถึง 8 จ้องผู้เล่นทันที กด Space วาร์ปไปจุดปะทะล่าสุด และกด C ฟังตำแหน่งและคะแนน`
                );
            } else if (currentRoomId !== "command_hq" && currentRoomId !== "default" && currentRoomStatus === "waiting") {
                playSFXPanned("welcome back.ogg", 0, 0.75);
                const totalHumans = (otherPlayers ? otherPlayers.filter(p => !p.is_bot).length : 0) + 1;
                if (isRoomCreator) {
                    announceToPlayer(
                        `เข้าสู่สมรภูมิจริง ${d.room_name}! สังกัด ${playerState.team_name || 'ทีมอัลฟ่า'} พิกัด (${playerState.x}, ${playerState.y}). คุณเป็นเจ้าของห้อง: ผู้เล่นในสมรภูมิ ${totalHumans} นาย. คุณสามารถเดินสำรวจแผนที่และซ้อมยิงได้ เมื่อพร้อมออกรบให้กด G หรือกด Enter เพื่อเริ่มการรบ 4 ต่อ 4 ทันที!`
                    );
                } else {
                    announceToPlayer(
                        `เข้าสู่สมรภูมิจริง ${d.room_name}! สังกัด ${playerState.team_name || 'ทีมอัลฟ่า'} พิกัด (${playerState.x}, ${playerState.y}). สถานะ: กำลังรอเจ้าของห้อง (${currentRoomCreator}) กดเริ่มการรบ 4 ต่อ 4. มีผู้เล่นในสมรภูมิ ${totalHumans} นาย คุณสามารถเดินสำรวจแผนที่และซ้อมยิงก่อนได้.`
                    );
                }
            } else if (currentRoomId === "command_hq" || currentRoomId === "default") {
                playSFXPanned("welcome back.ogg", 0, 0.75);
                announceToPlayer(
                    `เข้าสู่ศูนย์บัญชาการทหารและสนามฝึกซ้อม! พิกัด (${playerState.x}, ${playerState.y}) หันหน้าไปทาง${getDirectionName(playerState.angle)}. มีอาวุธ กระสุน และหุ่นเป้าให้ซ้อมยิง. กด Enter เพื่อสร้างทีมหรือเลือกทีมออกปฏิบัติการ.`
                );
            } else if (isRoundIntermissionLocked()) {
                announceToPlayer(getRoundLockoutMessage(), false);
            } else {
                playSFXPanned("player_reconnected.wav", 0, 1.0);
                const reconMsg = `เชื่อมต่อกลับเข้าสู่สมรภูมิ ${d.room_name}! สังกัด ${playerState.team_name || 'ทีมอัลฟ่า'} เลือด HP ${playerState.hp}/${playerState.max_hp} พิกัด (${playerState.x}, ${playerState.y}) รอบที่ ${matchSummary.round_num || 1}/${matchSummary.max_rounds || 5} พร้อมปฏิบัติการต่อ!`;
                pushChatMessage({ type: "system", text: reconMsg });
                announceToPlayer(reconMsg, false);
            }
            focusGameStage();
        }
    } catch (e) {
        console.error("Failed to initialize game state:", e);
    }
}

async function switchMapRoom(targetRoomId) {
    if (!targetRoomId) targetRoomId = "command_hq";
    const oldRoomId = currentRoomId;
    currentRoomId = targetRoomId;
    window.ROOM_ID = targetRoomId;
    try {
        if (targetRoomId === "command_hq" || targetRoomId === "default") {
            localStorage.removeItem("pk_current_room_id");
        } else {
            localStorage.setItem("pk_current_room_id", targetRoomId);
        }
    } catch (e) {}

    const uname = getCurrentUsername();
    updateSocketQuery();
    const newUrl = (targetRoomId === "command_hq" || targetRoomId === "default")
        ? "/"
        : `/game?room_id=${encodeURIComponent(targetRoomId)}&username=${encodeURIComponent(uname)}`;
    if (window.history && window.history.replaceState) {
        window.history.replaceState({ room_id: targetRoomId }, "", newUrl);
    }

    if (socket && socket.connected) {
        socket.emit("switch_game_room", {
            old_room_id: oldRoomId,
            room_id: targetRoomId,
            username: uname
        });
    }

    closeMenu();
    await initGameWorld(targetRoomId);
    syncSocketRoomNow();
}
window.switchMapRoom = switchMapRoom;

window.addEventListener("popstate", (e) => {
    const urlParams = new URLSearchParams(window.location.search);
    const targetRoomId = urlParams.get("room_id") || "command_hq";
    if (targetRoomId !== currentRoomId) {
        switchMapRoom(targetRoomId);
    }
});

function updateWaitingBanner(roomName) {
    const banner = document.getElementById("waiting-match-banner");
    if (!banner) return;
    if (currentRoomId === "command_hq" || currentRoomId === "default" || currentRoomStatus !== "waiting") {
        banner.style.display = "none";
        return;
    }

    banner.style.display = "block";
    const titleEl = document.getElementById("waiting-banner-title");
    const descEl = document.getElementById("waiting-banner-desc");
    const startBtn = document.getElementById("waiting-start-match-btn");
    const totalHumans = (otherPlayers ? otherPlayers.filter(p => !p.is_bot).length : 0) + 1;
    const rName = roomName || window.ROOM_NAME || "ทีมปฏิบัติการ";

    if (isRoomCreator) {
        if (titleEl) titleEl.innerText = `คุณเป็นเจ้าของห้อง "${rName}" — กด [G] เพื่อเริ่มการรบ 4v4 ทันที!`;
        if (descEl) descEl.innerText = `มีผู้เล่นในสมรภูมิตอนนี้ ${totalHumans} นาย | ซ้อมยิงหุ่นเป้า/เดินสำรวจ เมื่อพร้อมแล้วกด G หรือ Enter เพื่อเริ่มรบ`;
        if (startBtn) startBtn.style.display = "inline-block";
    } else {
        if (titleEl) titleEl.innerText = `อยู่ในสมรภูมิจริง "${rName}" — กำลังรอเจ้าของห้อง (${currentRoomCreator}) กดเริ่มการรบ 4v4`;
        if (descEl) descEl.innerText = `มีผู้เล่นในสมรภูมิตอนนี้ ${totalHumans} นาย | คุณสามารถเดินสำรวจแผนที่ ซ้อมยิง และจัดตำแหน่งก่อนเริ่มรบ`;
        if (startBtn) startBtn.style.display = "none";
    }
}
window.updateWaitingBanner = updateWaitingBanner;

async function hostStartMatchNow() {
    if (!currentRoomId || currentRoomId === "command_hq" || currentRoomId === "default") return;
    announceToPlayer("กำลังสั่งเริ่มการรบ 4 ต่อ 4 ทันที...");
    try {
        const resp = await fetch("/api/start_match", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                room_id: currentRoomId,
                username: getCurrentUsername(),
                autofill_4v4: true
            })
        });
        const data = await resp.json();
        if (data.status === "success") {
            if (data.match_payload) {
                applyMatchStartedPayload(data.match_payload);
            }
        } else {
            announceToPlayer(data.msg || "ไม่สามารถเริ่มการรบได้");
            alert(data.msg || "ไม่สามารถเริ่มการรบได้");
        }
    } catch (e) {
        announceToPlayer("เกิดข้อผิดพลาดในการเริ่มการรบ");
    }
}
window.hostStartMatchNow = hostStartMatchNow;

function preloadWeaponAudio() {
    if (!playerState.slots) return;
    Object.values(playerState.slots).forEach(s => {
        if (s.draw_sfx) SoundStorage.cacheUrlInBackground(getAppUrl(`/api/audio/${encodeURIComponent(s.draw_sfx)}`), s.draw_sfx);
        if (s.reload_sfx) SoundStorage.cacheUrlInBackground(getAppUrl(`/api/audio/${encodeURIComponent(s.reload_sfx)}`), s.reload_sfx);
        if (s.empty_sfx) SoundStorage.cacheUrlInBackground(getAppUrl(`/api/audio/${encodeURIComponent(s.empty_sfx)}`), s.empty_sfx);
        (s.fire_sounds || []).forEach(fn => SoundStorage.cacheUrlInBackground(getAppUrl(`/api/audio/${encodeURIComponent(fn)}`), fn));
        (s.hit_sounds || []).forEach(fn => SoundStorage.cacheUrlInBackground(getAppUrl(`/api/audio/${encodeURIComponent(fn)}`), fn));
    });
    ["concrete.ogg", "concretestep1.ogg", "concretestep2.ogg", "wall.ogg", "error_beep.ogg", "weedstep1.ogg", "weedstep2.ogg", "weedstep3.ogg", "metalstep1.ogg", "metalstep2.ogg", "sandstep1.ogg", "sandstep2.ogg", "weedscuff.ogg", "get.ogg", "getbullet.ogg", "beep.ogg", "c4_beep1.ogg", "m_death1.ogg", "m_death2.ogg", "m_death3.ogg", "death.ogg", "revive.ogg", "win_5.ogg", "radio.ogg", "chat_team.ogg", "chat.ogg", "rico1.ogg", "rico2.ogg", "rico3.ogg", "rico4.ogg", "rico5.ogg", "ricometal1.ogg", "level.ogg", "syringe.ogg", "getbag.ogg"].forEach(fn => {
        SoundStorage.cacheUrlInBackground(getAppUrl(`/api/audio/${encodeURIComponent(fn)}`), fn);
    });
}

function getCurrentWeapon() {
    if (!playerState.slots) return null;
    return playerState.slots[String(playerState.current_slot)] || null;
}

function updateHUD() {
    const dirName = getDirectionName(playerState.angle);
    if (displayInfo) {
        displayInfo.innerText = ` พิกัด: (${playerState.x}, ${playerState.y}) |  ${dirName} | ${currentTileDesc}`;
    }

    const curW = getCurrentWeapon();
    const pNameEl = document.getElementById("hud-player-name");
    const lvlBadge = document.getElementById("hud-level-badge");
    const wBadge = document.getElementById("hud-weapon-badge");
    const aBadge = document.getElementById("hud-ammo-badge");
    const oBadge = document.getElementById("hud-online-badge");
    const hpFill = document.getElementById("hud-hp-fill");
    const hpText = document.getElementById("hud-hp-text");

    if (pNameEl) {
        if (playerState.is_spectator) {
            pNameEl.innerText = ` โหมดรับชมการต่อสู้ (ผู้ชม): ${playerState.username}`;
        } else {
            const teamTag = playerState.team === "bravo" ? " ผู้ก่อการร้าย (สีดำ)" : " หน่วยรบพิเศษ (สีเขียว)";
            const statusTag = playerState.alive === false ? " [ รอเพื่อนกด Enter ชุบชีวิต]" : "";
            pNameEl.innerText = `${teamTag}: ${playerState.username}${statusTag}`;
        }
    }
    if (lvlBadge) {
        let lvl = playerState.level || 1;
        let exp = playerState.exp || 0;
        let maxExp = playerState.max_exp || 100;
        lvlBadge.innerText = `⭐ Lv.${lvl} (EXP: ${exp}/${maxExp})`;
    }
    if (curW && wBadge && aBadge) {
        if (curW.empty) {
            wBadge.innerText = `อาวุธ: [${curW.slot_num}] (สล็อตว่างเปล่า)`;
            aBadge.innerText = `รังเพลิง: - | กด F เก็บอาวุธตามพื้น`;
        } else {
            let wLvl = curW.lvl || 1;
            wBadge.innerText = `อาวุธ: [${curW.slot_num}] ${curW.thai_name} (Lv.${wLvl})`;
            if (curW.requires_ammo) {
                let mags = curW.max_ammo > 0 ? Math.floor(curW.reserve_ammo / curW.max_ammo) : 0;
                aBadge.innerText = `รังเพลิง (Z): ${curW.chamber_ammo}/${curW.max_ammo} | แม็ก (A): ${mags} แม็ก (${curW.reserve_ammo} นัด)`;
            } else {
                aBadge.innerText = `รังเพลิง: อาวุธประชิด (ไม่ใช้กระสุน)`;
            }
        }
    }
    if (oBadge && matchSummary) {
        const maxR = matchSummary.max_rounds || 5;
        oBadge.innerText = ` รอบ ${matchSummary.round_num}/${maxR} |  รบพิเศษ ${matchSummary.alpha_alive}/${matchSummary.alpha_total} (ชนะ ${matchSummary.alpha_wins}) vs  ก่อการร้าย ${matchSummary.bravo_alive}/${matchSummary.bravo_total} (ชนะ ${matchSummary.bravo_wins})`;
    }
    if (hpFill && hpText) {
        let pct = Math.max(0, Math.min(100, (playerState.hp / (playerState.max_hp || 1000)) * 100));
        hpFill.style.width = `${pct}%`;
        const bloodBags = playerState.blood_bags !== undefined ? playerState.blood_bags : 10;
        hpText.innerText = `${playerState.hp}/${playerState.max_hp}`;
        const bloodBadge = document.getElementById("hud-blood-badge");
        if (bloodBadge) {
            bloodBadge.innerText = ` ถุงเลือด: ${bloodBags} ถุง (M)`;
        }
    }

    if (typeof updateMobileDualHUD === "function") {
        updateMobileDualHUD();
    }
    if (typeof updateSquadBar === "function") {
        updateSquadBar();
    }
    if (typeof updateSpectatorBroadcastHUD === "function") {
        updateSpectatorBroadcastHUD();
    }
    if (typeof updateSightedMobileEnterButton === "function") {
        updateSightedMobileEnterButton();
    }
}

function updateSightedMobileEnterButton() {
    if (currentUIMode !== "sighted_mobile") return;
    const btn = document.getElementById("sm-btn-enter");
    if (!btn || !playerState) return;

    const states = ["sm-enter-hq", "sm-enter-pickup", "sm-enter-revive", "sm-enter-wait", "sm-enter-armory"];
    let nextClass = "sm-enter-hq";
    let nextLabel = "📡 กดเปิดเมนูศูนย์บัญชาการ";

    if (playerState.is_spectator) {
        nextClass = "sm-enter-hq";
        nextLabel = "👁️ กดเปิดเมนูผู้ชม";
    } else {
        // 1. ตรวจเพื่อนร่วมทีมที่นอนหมดสติ ณ พิกัดเดียวกัน
        const downedHere = (otherPlayers || []).filter(
            p => p && p.team === playerState.team && !p.alive && p.x === playerState.x && p.y === playerState.y
        );
        if (downedHere.length > 0) {
            const waitSec = typeof computeMemberReviveSec === "function" ? computeMemberReviveSec(downedHere[0]) : 0;
            if (waitSec <= 0) {
                nextClass = "sm-enter-revive";
                nextLabel = `💉 กดเพื่อชุบชีวิต ${downedHere[0].username || "เพื่อน"}`;
            } else {
                nextClass = "sm-enter-wait";
                nextLabel = `⏳ รอชุบเพื่อน (${waitSec} วิ)`;
            }
        } else {
            // 2. ตรวจไอเทมที่ตกอยู่บนพื้นตรงจุดยืน (หรือรอบตัวระยะ 1 ก้าว)
            const canPickupNow = !(currentRoomId && currentRoomId !== "command_hq" && currentRoomId !== "default" && currentRoomStatus === "waiting");
            let foundItem = null;
            if (canPickupNow && Array.isArray(groundItems) && groundItems.length > 0) {
                foundItem = groundItems.find(it => it && it.x === playerState.x && it.y === playerState.y)
                    || groundItems.find(it => it && Math.abs(it.x - playerState.x) <= 1 && Math.abs(it.y - playerState.y) <= 1);
            }
            if (foundItem) {
                const rawName = String(foundItem.name || "ไอเทม").replace(/\s*\(.*?\)\s*/g, "").trim();
                const shortName = rawName.length > 14 ? (rawName.slice(0, 14) + "…") : rawName;
                nextClass = "sm-enter-pickup";
                nextLabel = `🎒 กดเพื่อเก็บ (${shortName})`;
            } else {
                nextClass = "sm-enter-hq";
                nextLabel = "📡 กดเปิดเมนูศูนย์บัญชาการ";
            }
        }
    }

    if (btn.dataset.lastState !== `${nextClass}|${nextLabel}`) {
        btn.dataset.lastState = `${nextClass}|${nextLabel}`;
        states.forEach(cls => btn.classList.remove(cls));
        btn.classList.add(nextClass);
        btn.textContent = nextLabel;
        btn.setAttribute("aria-label", nextLabel);
    }
}
window.updateSightedMobileEnterButton = updateSightedMobileEnterButton;

// ==========================================
//  SOCKET.IO EVENT HANDLERS
// ==========================================
socket.on("move_result", (d) => {
    if (!d) return;
    if (d.turned) {
        playerState.angle = (d.angle !== undefined) ? d.angle : playerState.angle;
        updateHUD();
        drawRadarCanvas();
        if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.updatePlayerAngle === "function") {
            try { window.Tactical3DRenderer.updatePlayerAngle(playerState.angle); } catch (e) {}
        }
        return;
    }

    if (inFlightMoves > 0) inFlightMoves--;
    const respSeq = (typeof d.seq === "number" && d.seq > 0) ? d.seq : 0;
    if (respSeq > lastAckMoveSeq) {
        lastAckMoveSeq = respSeq;
    }

    if (d.blocked) {
        // หากเซิร์ฟเวอร์แจ้งว่าก้าวเดินถูกบล็อก (ติดกำแพง/ขอบแผนที่/ล็อกพักรอบ) ให้ซิงค์พิกัดกลับมาที่ตำแหน่งจริงของเซิร์ฟเวอร์
        if (d.round_locked) {
            syncRoundLockoutFromPayload(d, { forceRoundOver: true, ensureBanner: true, silentAudio: true });
            stopAllTouchAndAutoLoops();
        }
        if (d.x !== undefined) playerState.x = d.x;
        if (d.y !== undefined) playerState.y = d.y;
        if (d.angle !== undefined) playerState.angle = d.angle;
        inFlightMoves = 0;
        lastAckMoveSeq = moveSeq;
        let now = Date.now();
        if (now - lastWallHitTime > 260) {
            lastWallHitTime = now;
            playSFXPanned(d.sfx || "wall.ogg", 0, 0.85);
        }
        if (d.msg) announceToPlayer(d.msg);
        updateHUD();
        drawRadarCanvas();
        if (window.Tactical3DRenderer) {
            try {
                if (typeof window.Tactical3DRenderer.updatePlayerCoords === "function") {
                    window.Tactical3DRenderer.updatePlayerCoords(playerState.x, playerState.y);
                }
                if (typeof window.Tactical3DRenderer.updatePlayerAngle === "function") {
                    window.Tactical3DRenderer.updatePlayerAngle(playerState.angle);
                }
            } catch (e) {}
        }
        return;
    }

    // ป้องกันการเด้งย้อนกลับ (Anti Rubber-Banding):
    // ซิงค์พิกัดจากเซิร์ฟเวอร์เฉพาะเมื่อคำตอบนี้เป็นก้าวล่าสุด (respSeq >= moveSeq) แล้วเท่านั้น!
    // หากยังมีก้าวใหม่กว่าที่เพิ่งกดเดินค้างส่งอยู่ (respSeq < moveSeq) ห้ามดึงพิกัดย้อนกลับเด็ดขาด
    if ((respSeq > 0 && respSeq >= moveSeq) || (respSeq === 0 && inFlightMoves === 0)) {
        playerState.x = d.x;
        playerState.y = d.y;
        playerState.angle = d.angle;
        inFlightMoves = 0;
    }

    if (d.tile_desc) currentTileDesc = d.tile_desc;
    if (d.where) currentTileWhere = d.where;
    // ซิงค์รายการไอเทมบนพิกัดจริงจากเซิร์ฟเวอร์ (ป้องกันเสียง get.ogg หลอกเมื่อไอเทมถูกเก็บไปแล้ว)
    const serverItemsHere = Array.isArray(d.ground_items_here) ? d.ground_items_here : [];
    if (d.x !== undefined && d.y !== undefined) {
        const hereUids = new Set(serverItemsHere.map(it => it && it.uid).filter(Boolean));
        groundItems = (groundItems || []).filter(it => !(it.x === d.x && it.y === d.y && !hereUids.has(it.uid)));
        serverItemsHere.forEach(it => {
            if (it && it.uid && !groundItems.some(g => g.uid === it.uid)) {
                groundItems.push(it);
            }
        });
    }
    const hasConfirmedItemHere = serverItemsHere.length > 0;
    const noticeSfx = (d.item_notice_sfx === "get.ogg" && !hasConfirmedItemHere) ? "" : (d.item_notice_sfx || "");
    if (noticeSfx) {
        setTimeout(() => playSFXPanned(noticeSfx, 0, 0.95), 45);
    }
    if (d.ambient) ambientSystem.play(d.ambient);
    if (d.msg && (noticeSfx || d.msg.includes("พบไอเทม") || d.msg.includes("ชุบชีวิต"))) {
        announceToPlayer(d.msg);
    }
    if (trackedTarget) {
        const curCoords = resolveTrackedCoords(trackedTarget);
        if (curCoords && curCoords.x === playerState.x && curCoords.y === playerState.y) {
            const reachedName = trackedTarget.name;
            if (trackedTarget.kind === "item") {
                if (hasConfirmedItemHere) {
                    // เล่น get.ogg เฉพาะเมื่อ noticeSfx ยังไม่ได้เล่น (ไม่ซ้ำซ้อน)
                    if (noticeSfx !== "get.ogg") {
                        playSFXPanned("get.ogg", 0, 0.95);
                    }
                    announceToPlayer((d.msg ? d.msg + " | " : "") + `คุณเดินมาถึงไอเทมแล้ว: ${reachedName} พิกัด (${playerState.x}, ${playerState.y}) กด Enter หรือ F เพื่อเก็บ`);
                } else {
                    // ไอเทมที่แทรคไว้ถูกคนอื่นหรือบอทเก็บไปแล้ว
                    trackedTarget = null;
                    if (typeof stopTrackingLoop === "function") stopTrackingLoop();
                    playSFXPanned("error_beep.ogg", 0, 0.8);
                    announceToPlayer(`ไอเทม ${reachedName} ที่พิกัด (${playerState.x}, ${playerState.y}) ถูกเก็บไปแล้ว ยกเลิกการแทรค`);
                }
            } else {
                // สำหรับคน ไม่ยกเลิกการแทรค เพราะคนสามารถเดินเคลื่อนที่ต่อได้ แจ้งเตือนว่าถึงจุดแล้ว
                playSFXPanned("beep.ogg", 0, 0.9);
                announceToPlayer((d.msg ? d.msg + " | " : "") + ` คุณอยู่ ณ พิกัดเดียวกับ: ${reachedName} แล้ว!`);
            }
        }
    }
    updateHUD();
    drawRadarCanvas();
    if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.updatePlayerCoords === "function") {
        try { window.Tactical3DRenderer.updatePlayerCoords(playerState.x, playerState.y); } catch (e) {}
    }
});

socket.on("round_locked", (d) => {
    if (!d) return;
    if (d.room_id && d.room_id !== currentRoomId) return;
    syncRoundLockoutFromPayload(d, { forceRoundOver: true, ensureBanner: true, silentAudio: true });
    notifyRoundLockout(d.msg || null);
});

socket.on("weapon_state", (d) => {
    if (!d) return;
    if (d.round_locked) {
        syncRoundLockoutFromPayload(d, { forceRoundOver: true, ensureBanner: true, silentAudio: true });
        stopAllTouchAndAutoLoops();
    }
    if (d.current_slot) playerState.current_slot = String(d.current_slot);
    if (d.slot_data && playerState.slots) {
        playerState.slots[String(d.current_slot)] = d.slot_data;
    }
    if (d.hp !== undefined) playerState.hp = d.hp;
    if (d.max_hp !== undefined) playerState.max_hp = d.max_hp;
    if (d.blood_bags !== undefined) playerState.blood_bags = d.blood_bags;
    if (typeof d.x === "number" && typeof d.y === "number" && inFlightMoves === 0) {
        playerState.x = d.x;
        playerState.y = d.y;
    }
    if (d.sfx) playSFXPanned(d.sfx, 0, 0.9);
    if (d.msg) announceToPlayer(d.msg);
    updateHUD();
    drawRadarCanvas();
});

socket.on("reload_started", (d) => {
    playerState.is_reloading = true;
    if (d.sfx) playSFXPanned(d.sfx, 0, 0.95);
    if (d.msg) announceToPlayer(d.msg);
    if (reloadTimer) clearTimeout(reloadTimer);
    reloadTimer = setTimeout(() => {
        playerState.is_reloading = false;
        socket.emit("finish_reload");
    }, d.reload_ms || 2000);
});

socket.on("fire_result", (d) => {
    if (d.slot_data && playerState.slots) {
        playerState.slots[String(d.current_slot)] = d.slot_data;
    }
    if (d.level !== undefined) playerState.level = d.level;
    if (d.exp !== undefined) playerState.exp = d.exp;
    if (d.max_exp !== undefined) playerState.max_exp = d.max_exp;
    if (d.hp !== undefined) playerState.hp = d.hp;
    if (d.max_hp !== undefined) playerState.max_hp = d.max_hp;

    const travelMs = d.travel_delay_ms || Math.min(320, 55 + (d.wall_dist || 1) * 18);
    if (d.fire_sfx) playSFXPanned(d.fire_sfx, 0, 1.0);
    if (window.Tactical3DRenderer) {
        window.Tactical3DRenderer.triggerLocalFireVFX(getCurrentWeapon(), d.wall_dist || 0, d.wall_hit, d.wall_x, d.wall_y);
    }
    if (d.hit_sfx) {
        setTimeout(() => playSFXPanned(d.hit_sfx, 0, 0.95), travelMs);
    }
    if (d.rico_sfx) {
        setTimeout(() => {
            if (d.wall_x !== undefined && d.wall_y !== undefined) {
                let sp = calculateSpatialPanVol(d.wall_x, d.wall_y, playerState.x, playerState.y, playerState.angle, 26.0);
                playSFXPanned(d.rico_sfx, sp.pan, Math.max(0.25, sp.vol * 0.9));
            } else {
                playSFXPanned(d.rico_sfx, 0, 0.8);
            }
        }, travelMs);
    }
    if (d.leveled_up) {
        setTimeout(() => playSFXPanned("online.ogg", 0, 0.95), 140);
    }
    if (d.hit_msg) {
        announceToPlayer(d.hit_msg);
    }
    updateHUD();
    drawRadarCanvas();
});

socket.on("armory_updated", (d) => {
    if (d.slots) playerState.slots = d.slots;
    if (d.current_slot) playerState.current_slot = String(d.current_slot);
    if (d.hp !== undefined) playerState.hp = d.hp;
    if (d.max_hp !== undefined) playerState.max_hp = d.max_hp;
    if (typeof d.x === "number" && typeof d.y === "number" && inFlightMoves === 0) {
        playerState.x = d.x;
        playerState.y = d.y;
    }
    if (d.sfx) playSFXPanned(d.sfx, 0, 0.9);
    if (d.msg) announceToPlayer(d.msg);
    preloadWeaponAudio();
    updateHUD();
    drawRadarCanvas();
});

let lastSelfDeathSfxTs = 0;
function pickClientDeathSfx(preferred) {
    if (preferred && typeof preferred === "string" && preferred.trim()) {
        return preferred.trim();
    }
    const pool = ["m_death1.ogg", "m_death2.ogg", "m_death3.ogg"];
    return pool[Math.floor(Math.random() * pool.length)];
}

socket.on("victim_downed", (d) => {
    if (!d) return;
    if (d.room_id && d.room_id !== currentRoomId) return;
    playerState.hp = 0;
    playerState.alive = false;
    setUnconsciousAudioEffect(true);
    const vig = document.getElementById("viewport-damage-vignette");
    if (vig) {
        vig.style.boxShadow = "inset 0 0 110px rgba(153, 27, 27, 0.92)";
        vig.style.background = "rgba(15, 23, 42, 0.55)";
    }
    const nowTs = Date.now();
    if (nowTs - lastSelfDeathSfxTs > 900) {
        lastSelfDeathSfxTs = nowTs;
        playSFXPanned(pickClientDeathSfx(d.death_sfx), 0, 1.0);
    }
    announceToPlayer(`คุณถูก ${d.attacker || 'ศัตรู'} ยิงล้มลงหมดสติที่พิกัด (${d.x || playerState.x}, ${d.y || playerState.y})! รอเพื่อนร่วมทีมเดินมาที่พิกัดนี้แล้วกด Enter เพื่อชุบชีวิต`);
    syncDownedBeeSwarms();
    updateHUD();
    drawRadarCanvas();
});

socket.on("victim_damaged", (d) => {
    if (!d) return;
    if (d.room_id && d.room_id !== currentRoomId) return;
    playerState.hp = d.hp;
    playerState.max_hp = d.max_hp || 1000;
    playSFXPanned("revolverhit.ogg", 0, 1.0);
    const vig = document.getElementById("viewport-damage-vignette");
    if (vig) {
        vig.style.boxShadow = "inset 0 0 65px rgba(239, 68, 68, 0.85)";
        setTimeout(() => {
            if (playerState.alive) vig.style.boxShadow = "none";
        }, 320);
    }
    announceToPlayer(`คุณถูกทหาร ${d.attacker || 'ศัตรู'} โจมตี เสียเลือด ${d.damage} หน่วย! เหลือเลือด HP ${d.hp} ทับ ${d.max_hp || 1000}`);
    updateHUD();
});

socket.on("victim_revived", (d) => {
    if (!d) return;
    if (d.room_id && d.room_id !== currentRoomId) return;
    playerState.alive = true;
    playerState.hp = Math.round((playerState.max_hp || 1000) * 0.70);
    setUnconsciousAudioEffect(false);
    const vig = document.getElementById("viewport-damage-vignette");
    if (vig) {
        vig.style.boxShadow = "none";
        vig.style.background = "transparent";
    }
    playSFXPanned("revive.ogg", 0, 1.0);
    announceToPlayer(`ทหาร ${d.reviver || 'เพื่อนร่วมทีม'} ชุบชีวิตคุณที่พิกัด (${d.x || playerState.x}, ${d.y || playerState.y}) สำเร็จ!`);
    syncDownedBeeSwarms();
    updateHUD();
    drawRadarCanvas();
});

socket.on("world_sync", (d) => {
    if (!d) return;
    // ป้องกันการรับข้อมูล world_sync จากห้องอื่นมาทับสถานะห้องปัจจุบัน
    if (d.room_id && d.room_id !== currentRoomId) return;

    const prevStatus = currentRoomStatus;
    if (d.room_status) {
        currentRoomStatus = d.room_status;
        updateWaitingBanner(d.room_name);
    }
    if (d.creator) {
        currentRoomCreator = d.creator;
        isRoomCreator = Boolean(getCurrentUsername() === currentRoomCreator || !currentRoomCreator);
    }
    const myName = (playerState && playerState.username) || getCurrentUsername();
    const justStartedMatch = (prevStatus === "waiting" && currentRoomStatus === "playing");

    if (d.all_players && d.all_players[myName]) {
        const me = d.all_players[myName];
        if (typeof me.alive === "boolean" && playerState.alive !== me.alive) {
            playerState.alive = me.alive;
            setUnconsciousAudioEffect(!playerState.alive);
        }
        if (typeof me.hp === "number") {
            playerState.hp = me.hp;
        }
        if (typeof me.max_hp === "number") {
            playerState.max_hp = me.max_hp;
        }
        if (typeof me.downed_at === "number") {
            playerState.downed_at = me.downed_at;
        }
        if (typeof me.revive_wait_sec === "number") {
            playerState.revive_wait_sec = me.revive_wait_sec;
        }
        if (typeof me.revive_ready === "boolean") {
            playerState.revive_ready = me.revive_ready;
        }
        // ซิงค์ทีมให้ตรงกับเซิร์ฟเวอร์เสมอ ป้องกันฝั่งคลาดเคลื่อน
        if (me.team && (me.team === "alpha" || me.team === "bravo") && !playerState.is_spectator) {
            playerState.team = me.team;
            if (me.team_name) playerState.team_name = me.team_name;
        }
        // หากเพิ่งเปลี่ยนสถานะจาก waiting -> playing ผ่าน world_sync (เช่น พลาด event match_started)
        // ให้ย้ายพิกัดกลับฐานทัพและเริ่มเล่นได้ทันที! (สำหรับผู้ชมใช้พิกัดอิสระ/ติดตามฝั่ง Client แทน ไม่ทับจากเซิร์ฟเวอร์)
        if (!playerState.is_spectator) {
            if (justStartedMatch) {
                inFlightMoves = 0;
                lastAckMoveSeq = moveSeq;
                if (typeof me.x === "number") playerState.x = me.x;
                if (typeof me.y === "number") playerState.y = me.y;
                if (typeof me.angle === "number") playerState.angle = me.angle;
                if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.resetMapState === "function") {
                    try { window.Tactical3DRenderer.resetMapState(playerState.x, playerState.y, playerState.angle); } catch (e) {}
                }
                const t = mapGridLookup.get(`${playerState.x},${playerState.y}`);
                if (t) {
                    currentTileDesc = t.description;
                    currentTileWhere = t.where;
                }
            } else if (typeof me.x === "number" && typeof me.y === "number") {
                // ซิงค์พิกัดจาก world_sync เฉพาะเมื่อเซิร์ฟเวอร์ประมวลผลครบทุกก้าวที่ส่งไปแล้ว (srvSeq >= moveSeq)
                // หรือผู้เล่นหยุดเดินนานกว่า 2.2 วินาทีแล้วเท่านั้น ป้องกัน packet เก่าดึงตัวละครเด้งกลับ 3 ก้าว!
                const idleMs = Date.now() - lastStepTime;
                const srvSeq = (typeof me.last_move_seq === "number") ? me.last_move_seq : 0;
                const serverCaughtUp = (srvSeq >= moveSeq) && (idleMs > 450);
                const hardIdleReconcile = (idleMs > 2200);
                if (serverCaughtUp || hardIdleReconcile) {
                    inFlightMoves = 0;
                    if (playerState.x !== me.x || playerState.y !== me.y) {
                        playerState.x = me.x;
                        playerState.y = me.y;
                        if (typeof me.angle === "number") playerState.angle = me.angle;
                        if (window.Tactical3DRenderer) {
                            if (typeof window.Tactical3DRenderer.updatePlayerCoords === "function") {
                                try { window.Tactical3DRenderer.updatePlayerCoords(playerState.x, playerState.y); } catch (e) {}
                            }
                            if (typeof window.Tactical3DRenderer.updatePlayerAngle === "function") {
                                try { window.Tactical3DRenderer.updatePlayerAngle(playerState.angle); } catch (e) {}
                            }
                        }
                        const t = mapGridLookup.get(`${playerState.x},${playerState.y}`);
                        if (t) {
                            currentTileDesc = t.description;
                            currentTileWhere = t.where;
                        }
                    }
                }
            }
        }
    }
    if (Array.isArray(d.other_players)) {
        otherPlayers = d.other_players.filter(p => p.username !== myName);
        window.otherPlayers = otherPlayers;
    }
    if (Array.isArray(d.targets)) {
        worldTargets = d.targets;
        window.worldTargets = worldTargets;
    }
    if (Array.isArray(d.ground_items)) {
        groundItems = d.ground_items;
        window.groundItems = groundItems;
        if (trackedTarget && trackedTarget.kind === "item") {
            const stillActive = groundItems.some(it => it.uid === trackedTarget.id);
            if (!stillActive) {
                stopTrackingTarget(false);
            }
        }
    }
    if (Array.isArray(d.landmarks)) {
        mapLandmarks = d.landmarks;
    }
    if (d.match) {
        matchSummary = Object.assign({}, matchSummary, d.match);
        syncRoundLockoutFromPayload(d.match, { ensureBanner: true, silentAudio: false });
    }
    if (d.team_orders) {
        currentTeamOrders = Object.assign({}, currentTeamOrders, d.team_orders);
    }
    if (d.team_leaders) {
        currentTeamLeaders = Object.assign({}, currentTeamLeaders, d.team_leaders);
    }
    window.playerState = playerState;
    if (justStartedMatch) {
        syncRoundLockoutFromPayload({ round_over: false, match_over: false, round_remaining_sec: 0, next_round_at: 0 });
        hideRoundTransitionBanner();
        hideVictoryModal();
        closeMenu(true);
        if (Date.now() - lastMatchStartTs > 1500) {
            lastMatchStartTs = Date.now();
            playSFXPanned("round_start.wav", 0, 1.0);
            const msg = "เจ้าของห้องเริ่มการรบแล้ว! สมรภูมิ 4v4 เริ่มต้นขึ้น! สมาชิกและบอททุกคนเข้าประจำตำแหน่ง!";
            pushChatMessage({ type: "system", text: msg });
            announceToPlayer(msg, false);
        }
        focusGameStage();
    }
    if (typeof syncSpectatorPose === "function") {
        syncSpectatorPose();
    }
    syncDownedBeeSwarms();
    updateHUD();
    drawRadarCanvas();
});

let roundTransitionTimer = null;

function showRoundTransitionBanner(d, options = {}) {
    const banner = document.getElementById("round-transition-banner");
    if (!banner) return;
    const titleEl = document.getElementById("round-transition-title");
    const scoreEl = document.getElementById("round-transition-score");
    const timerEl = document.getElementById("round-transition-timer");

    const rNum = (d && d.round_num) || matchSummary.round_num || 1;
    const maxR = (d && d.max_rounds) || matchSummary.max_rounds || 5;
    const nextR = Math.min(maxR, rNum + 1);
    const winnerTeam = (d && d.winner_team) || "";
    const winnerName = (d && d.winner_team_name) || (winnerTeam === "alpha" ? "หน่วยรบพิเศษ" : (winnerTeam === "bravo" ? "ผู้ก่อการร้าย" : "พักระหว่างรอบ"));
    const aWins = (d && d.alpha_wins !== undefined) ? d.alpha_wins : (matchSummary.alpha_wins || 0);
    const bWins = (d && d.bravo_wins !== undefined) ? d.bravo_wins : (matchSummary.bravo_wins || 0);

    let initSec = 30;
    if (d && typeof d.round_remaining_sec === "number" && d.round_remaining_sec > 0) {
        initSec = Math.ceil(d.round_remaining_sec);
    } else if (d && typeof d.next_round_at === "number" && d.next_round_at > 0) {
        initSec = Math.max(1, Math.ceil(d.next_round_at - Date.now() / 1000));
    }
    roundLockoutUntilMs = Date.now() + initSec * 1000;
    matchSummary.round_over = true;
    matchSummary.match_over = false;
    matchSummary.alpha_wins = aWins;
    matchSummary.bravo_wins = bWins;
    matchSummary.round_remaining_sec = initSec;
    stopAllTouchAndAutoLoops();
    stopAllDownedBeeLoops(true);

    if (titleEl) {
        titleEl.textContent = winnerTeam
            ? `จบรอบที่ ${rNum}/${maxR}: ${winnerName} ชนะรอบนี้!`
            : `จบรอบที่ ${rNum}/${maxR} — พักเตรียมความพร้อมก่อนรอบที่ ${nextR}`;
        titleEl.style.color = winnerTeam === "alpha" ? "#22c55e" : (winnerTeam === "bravo" ? "#f8fafc" : "#fbbf24");
    }
    if (scoreEl) {
        scoreEl.textContent = `ทหาร ${aWins} - ${bWins} ผู้ก่อการร้าย (พักรอบ 30 วินาที — ล็อกการควบคุมชั่วคราว)`;
    }
    if (timerEl) {
        timerEl.textContent = "";
        timerEl.appendChild(document.createTextNode(`เตรียมตัว... เริ่มรอบที่ ${nextR} ในอีก `));
        const span = document.createElement("span");
        span.id = "round-countdown-seconds";
        span.textContent = String(initSec);
        timerEl.appendChild(span);
        timerEl.appendChild(document.createTextNode(" วินาที"));
    }

    banner.style.display = "block";
    const vKey = getVictoryEventKey(d, false);
    if (!options.silentAudio && lastVictoryAnnouncedKey !== vKey) {
        lastVictoryAnnouncedKey = vKey;
        playSFXPanned((d && d.sfx) || "win_5.ogg", 0, 1.0);
        const detailMsg = (d && d.msg) ? d.msg : `จบรอบที่ ${rNum} จาก ${maxR} รอบ: ${winnerName} ชนะรอบนี้ | ${getRoundLockoutMessage()}`;
        pushChatMessage({ type: "system", text: detailMsg });
        announceToPlayer(detailMsg, false);
    }

    if (roundTransitionTimer) clearInterval(roundTransitionTimer);
    roundTransitionTimer = setInterval(() => {
        if (!isRoundIntermissionLocked()) {
            clearInterval(roundTransitionTimer);
            roundTransitionTimer = null;
            return;
        }
        const rem = Math.max(0, Math.ceil((roundLockoutUntilMs - Date.now()) / 1000));
        const countSpan = document.getElementById("round-countdown-seconds");
        if (countSpan) countSpan.textContent = String(rem);
        if (rem <= 0) {
            clearInterval(roundTransitionTimer);
            roundTransitionTimer = null;
            if (timerEl) timerEl.textContent = "กำลังเริ่มรอบใหม่...";
        }
    }, 500);
}

function hideRoundTransitionBanner() {
    if (roundTransitionTimer) {
        clearInterval(roundTransitionTimer);
        roundTransitionTimer = null;
    }
    const banner = document.getElementById("round-transition-banner");
    if (banner) banner.style.display = "none";
}

function showMatchSummaryModal(d, options = {}) {
    const modal = document.getElementById("victory-modal");
    if (!modal) return;
    stopAllTouchAndAutoLoops();
    matchSummary.round_over = true;
    matchSummary.match_over = true;
    const banner = document.getElementById("victory-winner-banner");
    const scoreText = document.getElementById("victory-score-text");
    const scoreBody = document.getElementById("victory-scoreboard-body");

    const aWins = (d && d.alpha_wins !== undefined) ? d.alpha_wins : (matchSummary.alpha_wins || 0);
    const bWins = (d && d.bravo_wins !== undefined) ? d.bravo_wins : (matchSummary.bravo_wins || 0);
    const mWinner = (d && d.match_winner) || (aWins > bWins ? "alpha" : (bWins > aWins ? "bravo" : "draw"));
    const mWinnerName = (d && d.match_winner_name) || (mWinner === "alpha" ? "หน่วยรบพิเศษ" : (mWinner === "bravo" ? "ผู้ก่อการร้าย" : "เสมอกันทั้งสองฝ่าย"));

    if (banner) {
        if (mWinner === "draw") {
            banner.textContent = `การแข่งขันสิ้นสุด: เสมอกันทั้งสองฝ่าย (${aWins} - ${bWins})`;
            banner.style.color = "#fbbf24";
            banner.style.borderColor = "#fbbf24";
        } else {
            banner.textContent = `แชมป์เปี้ยน: ${mWinnerName} ชนะเลิศ!`;
            banner.style.color = mWinner === "alpha" ? "#22c55e" : "#f8fafc";
            banner.style.borderColor = mWinner === "alpha" ? "#22c55e" : "#38bdf8";
        }
    }

    if (scoreText) {
        scoreText.textContent = `คะแนนรวม 5 รอบ: หน่วยรบพิเศษ ${aWins} - ${bWins} ผู้ก่อการร้าย`;
    }

    // เติมเหรียญรางวัลเกียรติยศหลังจบแมตช์ (MVP / มือปืน / หมอสนาม / First Blood)
    const medalsRow = document.getElementById("victory-medals-row");
    const awardsList = (d && Array.isArray(d.awards)) ? d.awards : [];
    const mvpUser = (d && d.mvp_username) || (awardsList.find(a => a.id === "mvp") || {}).username || null;
    if (medalsRow) {
        medalsRow.textContent = "";
        if (awardsList.length > 0) {
            medalsRow.style.display = "grid";
            awardsList.forEach((aw) => {
                const card = document.createElement("div");
                card.className = `medal-card medal-${aw.id || "mvp"}`;

                const iconEl = document.createElement("div");
                iconEl.className = "medal-icon";
                iconEl.setAttribute("aria-hidden", "true");
                iconEl.textContent = aw.icon || "🏅";

                const titleEl = document.createElement("div");
                titleEl.className = "medal-title";
                titleEl.textContent = aw.title || "";

                const userEl = document.createElement("div");
                userEl.className = "medal-user";
                userEl.textContent = aw.username || "";

                const detailEl = document.createElement("div");
                detailEl.className = "medal-detail";
                detailEl.textContent = aw.detail || "";

                card.appendChild(iconEl);
                card.appendChild(titleEl);
                card.appendChild(userEl);
                card.appendChild(detailEl);
                medalsRow.appendChild(card);
            });
        } else {
            medalsRow.style.display = "none";
        }
    }

    // เติมข้อมูลตารางสรุปคะแนนผู้เล่นและบอททั้ง 8 นาย (ใช้ textContent ป้องกัน XSS)
    if (scoreBody) {
        scoreBody.textContent = "";
        const playersList = (d && Array.isArray(d.scoreboard)) ? d.scoreboard : [];
        playersList.forEach((p, idx) => {
            const tr = document.createElement("tr");
            tr.style.borderBottom = "1px solid rgba(51,65,85,0.6)";
            if (p.username === playerState.username) {
                tr.style.background = "rgba(56,189,248,0.18)";
                tr.style.fontWeight = "bold";
            }
            const botBadge = p.is_bot ? " (บอท)" : "";

            const tdName = document.createElement("td");
            tdName.style.padding = "8px 10px";
            tdName.style.color = p.team === "bravo" ? "#f1f5f9" : "#4ade80";
            tdName.textContent = `${idx + 1}. ${p.username || ""}${botBadge}`;
            if (mvpUser && p.username === mvpUser) {
                const mvpBadge = document.createElement("span");
                mvpBadge.className = "mvp-table-badge";
                mvpBadge.textContent = "🏆 MVP";
                tdName.appendChild(mvpBadge);
            }

            const tdKills = document.createElement("td");
            tdKills.style.padding = "8px 6px";
            tdKills.style.textAlign = "center";
            tdKills.style.color = "#4ade80";
            tdKills.textContent = String(p.kills || 0);

            const tdDeaths = document.createElement("td");
            tdDeaths.style.padding = "8px 6px";
            tdDeaths.style.textAlign = "center";
            tdDeaths.style.color = "#f87171";
            tdDeaths.textContent = String(p.deaths || 0);

            const tdRevives = document.createElement("td");
            tdRevives.style.padding = "8px 6px";
            tdRevives.style.textAlign = "center";
            tdRevives.style.color = "#38bdf8";
            tdRevives.textContent = String(p.revives || 0);

            const tdLvl = document.createElement("td");
            tdLvl.style.padding = "8px 6px";
            tdLvl.style.textAlign = "center";
            tdLvl.style.color = "#fbbf24";
            tdLvl.textContent = `Lv.${p.level || 1}`;

            tr.appendChild(tdName);
            tr.appendChild(tdKills);
            tr.appendChild(tdDeaths);
            tr.appendChild(tdRevives);
            tr.appendChild(tdLvl);
            scoreBody.appendChild(tr);
        });
    }

    modal.style.display = "flex";
    stopAllDownedBeeLoops(true);
    const replayBtn = document.getElementById("victory-btn-replay");
    if (replayBtn) replayBtn.focus();

    const mKey = getVictoryEventKey(d, true);
    if (!options.silentAudio && lastVictoryAnnouncedKey !== mKey) {
        lastVictoryAnnouncedKey = mKey;
        playSFXPanned((d && d.sfx) || "win_5.ogg", 0, 1.0);
        const mvpAnnounce = mvpUser ? ` รางวัล MVP ประจำสมรภูมิได้แก่ ${mvpUser}!` : "";
        const matchEndMsg = (d && d.msg)
            ? `${d.msg}${mvpAnnounce} กด 1 เพื่อเริ่มแข่งใหม่ 5 รอบ กด 2 กลับห้องจัดทีม กด 3 กลับศูนย์บัญชาการทหาร`
            : `การแข่งขันครบ 5 รอบสิ้นสุดลงแล้ว! ${mWinnerName} เป็นผู้ชนะเลิศของสมรภูมิ!${mvpAnnounce} ผลสกอร์สุดท้าย หน่วยรบพิเศษ ${aWins} ต่อ ${bWins} ผู้ก่อการร้าย กด 1 เพื่อเริ่มแข่งใหม่ 5 รอบ กด 2 กลับห้องจัดทีม กด 3 กลับศูนย์บัญชาการทหาร`;
        pushChatMessage({ type: "system", text: matchEndMsg });
        setTimeout(() => {
            announceToPlayer(matchEndMsg, false);
        }, 100);
    }
}

function showVictoryModal(d) {
    if (d && d.is_match_over) {
        showMatchSummaryModal(d);
    } else {
        showRoundTransitionBanner(d);
    }
}

function hideVictoryModal() {
    const modal = document.getElementById("victory-modal");
    if (modal) modal.style.display = "none";
}

function announceMatchScores() {
    if (!matchSummary) {
        announceToPlayer("ยังไม่มีข้อมูลคะแนนการรบ");
        return;
    }
    const aWins = matchSummary.alpha_wins || 0;
    const bWins = matchSummary.bravo_wins || 0;
    const round = matchSummary.round_num || 1;
    const maxR = matchSummary.max_rounds || 5;
    const aAlive = matchSummary.alpha_alive || 0;
    const aTotal = matchSummary.alpha_total || 0;
    const bAlive = matchSummary.bravo_alive || 0;
    const bTotal = matchSummary.bravo_total || 0;
    announceToPlayer(`สถานการณ์รอบที่ ${round} จาก ${maxR} รอบ: คะแนน หน่วยรบพิเศษ ${aWins} ต่อ ${bWins} ผู้ก่อการร้าย | หน่วยรบพิเศษรอด ${aAlive}/${aTotal} นาย | ผู้ก่อการร้ายรอด ${bAlive}/${bTotal} นาย`);
}

// ==========================================
//  ESPORTS SPECTATOR OBSERVER SYSTEM (Follow POV + Silent No-Clip Free-Cam + Live Announcer)
// ==========================================
const spectatorViewState = {
    mode: "free",          // "free" | "follow"
    followTarget: null,    // username of followed fighter
    cameraView: "tps",     // "tps" | "fps" | "drone"
    x: 50,
    y: 50,
    angle: 0,
    lastAction: null,      // { x, y, zone, ts, label }
    lastClashAnnounceTs: 0,
    lastClashX: 50,
    lastClashY: 50
};
window.spectatorViewState = spectatorViewState;

function getSpectatorSortedTeams() {
    const fighters = (otherPlayers || []).filter(p => p && !p.is_spectator && (p.team === "alpha" || p.team === "bravo"));
    const sortFn = (a, b) => {
        const aBot = a.is_bot ? 1 : 0;
        const bBot = b.is_bot ? 1 : 0;
        if (aBot !== bBot) return aBot - bBot;
        return String(a.username || "").localeCompare(String(b.username || ""));
    };
    const alpha = fighters.filter(p => p.team === "alpha").sort(sortFn).slice(0, 4);
    const bravo = fighters.filter(p => p.team === "bravo").sort(sortFn).slice(0, 4);
    return { alpha, bravo };
}

function getZoneLabelAt(gx, gy) {
    const tile = mapGridLookup.get(`${Math.round(gx)},${Math.round(gy)}`);
    if (tile && tile.description) {
        return String(tile.description).trim();
    }
    return "กลางสมรภูมิ";
}

function syncSpectatorPose() {
    if (!playerState || !playerState.is_spectator) return;
    if (spectatorViewState.mode === "follow" && spectatorViewState.followTarget) {
        const target = (otherPlayers || []).find(p => p && p.username === spectatorViewState.followTarget);
        if (target) {
            if (typeof target.x === "number") spectatorViewState.x = target.x;
            if (typeof target.y === "number") spectatorViewState.y = target.y;
            if (typeof target.angle === "number") spectatorViewState.angle = target.angle;
        }
    }
    playerState.x = spectatorViewState.x;
    playerState.y = spectatorViewState.y;
    playerState.angle = spectatorViewState.angle;
    if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.updatePlayerCoords === "function") {
        try {
            window.Tactical3DRenderer.updatePlayerCoords(playerState.x, playerState.y);
            window.Tactical3DRenderer.updatePlayerAngle(playerState.angle);
        } catch (e) {}
    }
}
window.syncSpectatorPose = syncSpectatorPose;

function spectatorFollowPlayer(username) {
    if (!playerState || !playerState.is_spectator || !username) return;
    const target = (otherPlayers || []).find(p => p && p.username === username && !p.is_spectator);
    if (!target) {
        announceToPlayer(`ไม่พบตัวละคร ${username} ในสมรภูมิขณะนี้`);
        return;
    }
    spectatorViewState.mode = "follow";
    spectatorViewState.followTarget = target.username;
    if (!["tps", "fps", "drone"].includes(spectatorViewState.cameraView)) {
        spectatorViewState.cameraView = "tps";
    }
    syncSpectatorPose();
    playSFXPanned("Select.ogg", 0, 0.45);
    const tShort = target.team === "bravo" ? "ผู้ก่อการร้าย" : "หน่วยรบพิเศษ";
    const statusTxt = target.alive === false ? "หมดสติ" : `เลือด ${target.hp || 0}/${target.max_hp || 1000}`;
    const viewLabel = spectatorViewState.cameraView === "fps" ? "บุคคลที่หนึ่ง" : (spectatorViewState.cameraView === "drone" ? "โดรนมุมสูง" : "ตามหลัง");
    announceToPlayer(`กำลังจ้อง ${target.username} (${tShort}, ${statusTxt}) พิกัด (${target.x}, ${target.y}) มุมกล้อง${viewLabel}`);
    syncDownedBeeSwarms();
    updateSpectatorBroadcastHUD();
    drawRadarCanvas();
}
window.spectatorFollowPlayer = spectatorFollowPlayer;

function spectatorFollowSlot(slotNum) {
    if (!playerState || !playerState.is_spectator) return;
    const { alpha, bravo } = getSpectatorSortedTeams();
    let target = null;
    if (slotNum >= 1 && slotNum <= 4) {
        target = alpha[slotNum - 1] || null;
    } else if (slotNum >= 5 && slotNum <= 8) {
        target = bravo[slotNum - 5] || null;
    }
    if (!target) {
        announceToPlayer(`ยังไม่มีผู้เล่นในช่องที่ ${slotNum}`);
        return;
    }
    spectatorFollowPlayer(target.username);
}
window.spectatorFollowSlot = spectatorFollowSlot;

function spectatorSetFreeMode(announce = true) {
    if (!playerState || !playerState.is_spectator) return;
    const wasFollowing = spectatorViewState.mode === "follow";
    spectatorViewState.mode = "free";
    spectatorViewState.followTarget = null;
    syncSpectatorPose();
    if (announce || wasFollowing) {
        const zone = getZoneLabelAt(spectatorViewState.x, spectatorViewState.y);
        announceToPlayer(`โหมดแพนกล้องอิสระ ณ ${zone} พิกัด (${spectatorViewState.x}, ${spectatorViewState.y}) กดลูกศรเพื่อเลื่อนกล้องได้ไร้เสียง`);
    }
    syncDownedBeeSwarms();
    updateSpectatorBroadcastHUD();
    drawRadarCanvas();
}
window.spectatorSetFreeMode = spectatorSetFreeMode;

function spectatorPanMove(action) {
    if (!playerState || !playerState.is_spectator) return;
    const wasFollowing = spectatorViewState.mode === "follow";
    if (wasFollowing) {
        spectatorViewState.mode = "free";
        spectatorViewState.followTarget = null;
        announceToPlayer("ปลดล็อกเข้าสู่โหมดแพนกล้องอิสระ", false);
    }
    const rad = ((spectatorViewState.angle || 0) * Math.PI) / 180;
    const fx = Math.round(Math.sin(rad));
    const fy = Math.round(Math.cos(rad));
    let dx = 0, dy = 0;
    if (action === "forward") { dx = fx; dy = fy; }
    else if (action === "backward") { dx = -fx; dy = -fy; }
    else if (action === "strafe_left") {
        const lRad = (((spectatorViewState.angle || 0) - 90) * Math.PI) / 180;
        dx = Math.round(Math.sin(lRad));
        dy = Math.round(Math.cos(lRad));
    } else if (action === "strafe_right") {
        const rRad = (((spectatorViewState.angle || 0) + 90) * Math.PI) / 180;
        dx = Math.round(Math.sin(rRad));
        dy = Math.round(Math.cos(rRad));
    } else {
        return;
    }
    const maxW = Math.max(20, (typeof mapWidth === "number" ? mapWidth : 100) - 2);
    const maxH = Math.max(20, (typeof mapHeight === "number" ? mapHeight : 100) - 2);
    // ทะลุกำแพงได้ (No-Clip) และไร้เสียงเดิน (Silent) เพื่อให้ผู้ชมแพนกล้องไปส่องจุดปะทะได้ทันที!
    spectatorViewState.x = Math.max(1, Math.min(maxW, (spectatorViewState.x || 50) + dx));
    spectatorViewState.y = Math.max(1, Math.min(maxH, (spectatorViewState.y || 50) + dy));
    syncSpectatorPose();
    syncDownedBeeSwarms();
    updateSpectatorBroadcastHUD();
    drawRadarCanvas();
}
window.spectatorPanMove = spectatorPanMove;

function spectatorTurnView(action) {
    if (!playerState || !playerState.is_spectator) return;
    if (spectatorViewState.mode === "follow") {
        spectatorViewState.mode = "free";
        spectatorViewState.followTarget = null;
    }
    if (action === "turn_left") {
        spectatorViewState.angle = ((spectatorViewState.angle - 90) % 360 + 360) % 360;
    } else if (action === "turn_right") {
        spectatorViewState.angle = ((spectatorViewState.angle + 90) % 360 + 360) % 360;
    } else if (action === "turn_back") {
        spectatorViewState.angle = ((spectatorViewState.angle + 180) % 360 + 360) % 360;
    } else if (action === "face_north") {
        spectatorViewState.angle = 0;
    } else {
        return;
    }
    syncSpectatorPose();
    syncDownedBeeSwarms();
    updateSpectatorBroadcastHUD();
    drawRadarCanvas();
}
window.spectatorTurnView = spectatorTurnView;

function spectatorCycleCameraView() {
    if (!playerState || !playerState.is_spectator) return;
    const order = ["tps", "fps", "drone"];
    const idx = order.indexOf(spectatorViewState.cameraView);
    spectatorViewState.cameraView = order[(idx + 1) % order.length];
    const labelMap = {
        tps: "มุมกล้องตามหลังตัวละคร (TPS)",
        fps: "มุมกล้องบุคคลที่หนึ่ง (FPS)",
        drone: "มุมกล้องโดรนมุมสูง"
    };
    playSFXPanned("Select.ogg", 0, 0.4);
    announceToPlayer(`เปลี่ยนเป็น ${labelMap[spectatorViewState.cameraView]}`);
    updateSpectatorBroadcastHUD();
}
window.spectatorCycleCameraView = spectatorCycleCameraView;

function spectatorJumpToLastAction() {
    if (!playerState || !playerState.is_spectator) return;
    const act = spectatorViewState.lastAction;
    if (!act || typeof act.x !== "number" || typeof act.y !== "number") {
        announceToPlayer("ยังไม่มีจุดปะทะล่าสุดในรอบนี้");
        return;
    }
    spectatorViewState.mode = "free";
    spectatorViewState.followTarget = null;
    spectatorViewState.x = act.x;
    spectatorViewState.y = act.y;
    syncSpectatorPose();
    playSFXPanned("Select.ogg", 0, 0.45);
    const zone = act.zone || getZoneLabelAt(act.x, act.y);
    announceToPlayer(`วาร์ปกล้องไปยังจุดปะทะล่าสุด: ${zone} พิกัด (${act.x}, ${act.y})`);
    syncDownedBeeSwarms();
    updateSpectatorBroadcastHUD();
    drawRadarCanvas();
}
window.spectatorJumpToLastAction = spectatorJumpToLastAction;

function recordSpectatorClash(x, y, actorName = "", allowAnnounce = true) {
    if (!playerState || !playerState.is_spectator) return;
    if (typeof x !== "number" || typeof y !== "number") return;
    const now = Date.now();
    const zone = getZoneLabelAt(x, y);
    spectatorViewState.lastAction = { x, y, zone, ts: now, label: actorName || "จุดปะทะ" };

    if (!allowAnnounce) return;
    const elapsedMs = now - (spectatorViewState.lastClashAnnounceTs || 0);
    const distFromLast = Math.abs(x - spectatorViewState.lastClashX) + Math.abs(y - spectatorViewState.lastClashY);
    // คุมความถี่อย่างเป็นธรรมชาติไม่ให้รก: ประกาศเฉพาะเมื่อห่างจากครั้งก่อน >= 12 วินาที หรือย้ายโซนปะทะใหม่ไกล >= 18 ก้าว (อย่างน้อย 6 วิ)
    if (elapsedMs >= 12000 || (distFromLast >= 18 && elapsedMs >= 6000)) {
        spectatorViewState.lastClashAnnounceTs = now;
        spectatorViewState.lastClashX = x;
        spectatorViewState.lastClashY = y;
        const msg = `เกิดการปะทะกันที่บริเวณ ${zone} พิกัด (${x}, ${y}) (กด Space วาร์ปกล้องไปดูได้)`;
        pushChatMessage({ type: "system", text: msg });
        announceToPlayer(msg, false);
    }
}

function announceSpectatorLocationAndScore() {
    const round = matchSummary.round_num || 1;
    const maxR = matchSummary.max_rounds || 5;
    const aWins = matchSummary.alpha_wins || 0;
    const bWins = matchSummary.bravo_wins || 0;
    const { alpha, bravo } = getSpectatorSortedTeams();
    const aAlive = alpha.filter(p => p.alive !== false && (p.hp || 0) > 0).length;
    const bAlive = bravo.filter(p => p.alive !== false && (p.hp || 0) > 0).length;
    const zone = getZoneLabelAt(spectatorViewState.x, spectatorViewState.y);

    let viewTxt = `กล้องอิสระอยู่ที่ ${zone} พิกัด (${spectatorViewState.x}, ${spectatorViewState.y})`;
    if (spectatorViewState.mode === "follow" && spectatorViewState.followTarget) {
        const t = (otherPlayers || []).find(p => p && p.username === spectatorViewState.followTarget);
        if (t) {
            const st = t.alive === false ? "หมดสติ" : `เลือด ${t.hp || 0}/${t.max_hp || 1000}`;
            viewTxt = `กำลังจ้อง ${t.username} (${st}) ที่ ${zone} พิกัด (${t.x}, ${t.y})`;
        }
    }
    announceToPlayer(`${viewTxt} | รอบที่ ${round}/${maxR}: ทหาร ${aWins} ต่อ ${bWins} ผู้ก่อการร้าย (รอด ${aAlive} ต่อ ${bAlive})`);
}

function announceSpectatorStatus() {
    const modeDesc = spectatorViewState.mode === "follow" && spectatorViewState.followTarget
        ? `กำลังจ้อง ${spectatorViewState.followTarget}`
        : `โหมดแพนกล้องอิสระ พิกัด (${spectatorViewState.x}, ${spectatorViewState.y})`;
    announceToPlayer(`โหมดรับชมการต่อสู้ (${modeDesc}) — กด Enter เปิดเมนูผู้ชม, ลูกศรแพนกล้องไร้เสียง, เลข 1-8 สลับจ้องตัวละคร, Space วาร์ปไปจุดปะทะล่าสุด, C ฟังคะแนน`);
}

function updateSpectatorBroadcastHUD() {
    const isSpec = Boolean(playerState && playerState.is_spectator);
    if (document.body) {
        document.body.classList.toggle("is-spectator-mode", isSpec);
    }
    const hud = document.getElementById("spectator-broadcast-hud");
    if (!hud) return;
    const show = Boolean(isSpec && currentUIMode !== "blind_mobile");
    if (!show) {
        hud.style.display = "none";
        return;
    }
    hud.style.display = "flex";
    const { alpha, bravo } = getSpectatorSortedTeams();

    const renderTeamList = (containerId, members, baseSlot, teamClass) => {
        const el = document.getElementById(containerId);
        if (!el) return;
        el.textContent = "";
        members.forEach((m, idx) => {
            const isAlive = m.alive !== false && (m.hp || 0) > 0;
            const maxHp = Math.max(1, m.max_hp || 1000);
            const hpPct = isAlive ? Math.max(0, Math.min(100, Math.round(((m.hp || 0) / maxHp) * 100))) : 0;
            const isFollowed = (spectatorViewState.mode === "follow" && spectatorViewState.followTarget === m.username);
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = `spec-player-chip ${teamClass}${isFollowed ? " is-followed" : ""}${!isAlive ? " is-downed" : ""}`;
            btn.onclick = () => spectatorFollowPlayer(m.username);
            btn.title = `คลิกเพื่อจ้อง ${m.username}`;

            const top = document.createElement("div");
            top.className = "spec-chip-top";
            const nm = document.createElement("span");
            nm.className = "spec-chip-name";
            nm.textContent = `${baseSlot + idx}. ${m.username}`;
            const hp = document.createElement("span");
            hp.className = "spec-chip-hp";
            hp.textContent = isAlive ? `${Math.round(m.hp || 0)}` : "ล้ม";
            top.appendChild(nm);
            top.appendChild(hp);

            const bar = document.createElement("div");
            bar.className = "spec-chip-bar";
            const fill = document.createElement("div");
            fill.className = "spec-chip-fill";
            fill.style.width = `${hpPct}%`;
            bar.appendChild(fill);

            btn.appendChild(top);
            btn.appendChild(bar);
            el.appendChild(btn);
        });
    };

    renderTeamList("spec-alpha-list", alpha, 1, "spec-alpha");
    renderTeamList("spec-bravo-list", bravo, 5, "spec-bravo");

    const scoreEl = document.getElementById("spec-score-center");
    if (scoreEl) {
        const aW = matchSummary.alpha_wins || 0;
        const bW = matchSummary.bravo_wins || 0;
        const rN = matchSummary.round_num || 1;
        const mR = matchSummary.max_rounds || 5;
        scoreEl.textContent = `รอบ ${rN}/${mR} • ทหาร ${aW} - ${bW} ผู้ก่อการร้าย`;
    }
    const modeEl = document.getElementById("spec-mode-pill");
    if (modeEl) {
        if (spectatorViewState.mode === "follow" && spectatorViewState.followTarget) {
            const vTag = spectatorViewState.cameraView === "fps" ? "FPS" : (spectatorViewState.cameraView === "drone" ? "โดรน" : "TPS");
            modeEl.textContent = `🎥 จ้อง: ${spectatorViewState.followTarget} (${vTag})`;
        } else {
            modeEl.textContent = `🎥 กล้องอิสระ (${spectatorViewState.x}, ${spectatorViewState.y})`;
        }
    }
}
window.updateSpectatorBroadcastHUD = updateSpectatorBroadcastHUD;

function playAgainNewRound() {
    hideVictoryModal();
    hideRoundTransitionBanner();
    announceToPlayer("กำลังเริ่มการแข่งขัน 5 รอบใหม่ทันที...");
    socket.emit("manage_team_bots", { action: "restart_round", room_id: currentRoomId });
}

let currentAssemblyRoomId = null;
window.currentAssemblyRoomId = null;

function goBackToTeamLobby() {
    hideVictoryModal();
    hideRoundTransitionBanner();
    const rId = window.ROOM_ID || currentRoomId || "default";
    openOperationAssemblyMenu(rId);
}

function goBackToMainLobby() {
    hideVictoryModal();
    hideRoundTransitionBanner();
    switchMapRoom("command_hq");
}
window.showVictoryModal = showVictoryModal;
window.hideVictoryModal = hideVictoryModal;
window.showRoundTransitionBanner = showRoundTransitionBanner;
window.hideRoundTransitionBanner = hideRoundTransitionBanner;
window.showMatchSummaryModal = showMatchSummaryModal;
window.playAgainNewRound = playAgainNewRound;
window.goBackToTeamLobby = goBackToTeamLobby;
window.goBackToMainLobby = goBackToMainLobby;

socket.on("assembly_event", (d) => {
    if (!d) return;
    if (window.currentAssemblyRoomId && d.room_id === window.currentAssemblyRoomId) {
        if (d.type === "room_disbanded") {
            window.currentAssemblyRoomId = null;
            closeMenu();
            playSFXPanned("offline.ogg", 0, 1.0);
            announceToPlayer(d.msg || "ทีมออกปฏิบัติการนี้ถูกยกเลิกแล้ว กลับสู่ห้องบัญชาการทหาร");
            switchMapRoom("command_hq");
            return;
        }
        if (d.sfx) {
            playSFXPanned(d.sfx, 0, 1.0);
        }
        if (d.msg) {
            announceToPlayer(d.msg);
        }
        openOperationAssemblyMenu(d.room_id, true);
    }
});

function applyMatchStartedPayload(d) {
    if (!d) return;
    if (d.room_id === "command_hq" || d.room_id === "default") return;
    if (currentRoomId === "command_hq" || currentRoomId === "default") return;
    if (d.room_id && d.room_id !== currentRoomId) return;

    currentRoomStatus = "playing";
    stopAllDownedBeeLoops(true);
    syncRoundLockoutFromPayload({
        round_num: d.round_num,
        max_rounds: d.max_rounds,
        alpha_wins: d.alpha_wins,
        bravo_wins: d.bravo_wins,
        round_over: false,
        match_over: false,
        next_round_at: 0,
        round_remaining_sec: 0
    });
    const banner = document.getElementById("waiting-match-banner");
    if (banner) banner.style.display = "none";
    updateWaitingBanner();
    hideRoundTransitionBanner();
    hideVictoryModal();
    closeMenu(true);

    const myName = (playerState && playerState.username) || getCurrentUsername();
    if (d.sync_all_players) {
        const allList = Object.values(d.sync_all_players);
        otherPlayers = allList.filter(p => p.username !== myName && !p.is_spectator);
        window.otherPlayers = otherPlayers;

        const me = d.sync_all_players[myName] || allList.find(p => p.username === myName || (p.username && myName && p.username.toLowerCase() === myName.toLowerCase()));
        if (me) {
            playerState.x = me.x;
            playerState.y = me.y;
            playerState.angle = me.angle;
            playerState.hp = me.hp;
            playerState.max_hp = me.max_hp;
            playerState.alive = me.alive;
            if (me.team) playerState.team = me.team;
            if (me.team_name) playerState.team_name = me.team_name;
            if (me.slots) playerState.slots = me.slots;
            if (me.blood_bags !== undefined) playerState.blood_bags = me.blood_bags;
            window.playerState = playerState;
            if (window.Tactical3DRenderer) {
                if (typeof window.Tactical3DRenderer.resetMapState === "function") {
                    window.Tactical3DRenderer.resetMapState(playerState.x, playerState.y, playerState.angle);
                }
                if (typeof window.Tactical3DRenderer.updatePlayerCoords === "function") {
                    window.Tactical3DRenderer.updatePlayerCoords(playerState.x, playerState.y);
                }
                if (typeof window.Tactical3DRenderer.updatePlayerAngle === "function") {
                    window.Tactical3DRenderer.updatePlayerAngle(playerState.angle);
                }
            }
            const t = mapGridLookup.get(`${playerState.x},${playerState.y}`);
            if (t) {
                currentTileDesc = t.description;
                currentTileWhere = t.where;
            }
        }
    }

    const nowTs = Date.now();
    if (nowTs - lastMatchStartTs > 1500) {
        lastMatchStartTs = nowTs;
        playSFXPanned(d.sfx || "round_start.wav", 0, 1.0);
        const startMsg = d.msg || "เจ้าของห้องเริ่มการรบแล้ว! สมาชิกทุกคนเข้าประจำตำแหน่ง!";
        pushChatMessage({ type: "system", text: startMsg });
        announceToPlayer(startMsg, false);
    }
    updateHUD();
    drawRadarCanvas();
    focusGameStage();
}

socket.on("match_started", (d) => {
    clearHQRadioQueue();
    applyMatchStartedPayload(d);
});

socket.on("hq_radio_voice", (d) => {
    enqueueHQRadioVoice(d);
});

// ==========================================
//  ESPORTS LIVE SHOUTCASTER VOICE PLAYER (โหมดผู้ชมเท่านั้น — กด M เปิด/ปิด)
// ==========================================
const casterVoiceSystem = {
    enabled: true,
    queuedClip: null,
    // แยก 2 ช่องเสียงนักพากย์คู่ดูโอพร้อมสเตอริโอแพนเล็กน้อยเหมือนโต๊ะพากย์จริง:
    // - นักพากย์ชาย (Puck): แพนซ้ายเล็กน้อย (-0.24)
    // - นักพากย์หญิง (Aoede): แพนขวาเล็กน้อย (+0.24)
    channels: {
        male: { pan: -0.24, source: null, gain: null, timer: null, level: 0, isPlaying: false, token: 0 },
        female: { pan: 0.24, source: null, gain: null, timer: null, level: 0, isPlaying: false, token: 0 },
    },

    updateUI() {
        const btn = document.getElementById("spec-caster-toggle-btn");
        if (btn) {
            btn.textContent = this.enabled ? "🎙️ พากย์: เปิด" : "🔇 พากย์: ปิด";
            btn.setAttribute("title", this.enabled ? "ปิดเสียงพากย์สด (M)" : "เปิดเสียงพากย์สด (M)");
        }
    },

    resolveLevel(d) {
        if (d && Number(d.priority_level) >= 1) {
            return Math.max(1, Math.min(4, Math.round(Number(d.priority_level))));
        }
        const prio = (d && d.priority) || "low";
        if (prio === "high") return 4;
        if (prio === "medium") return 2;
        return 1;
    },

    resolveChannelKey(d) {
        const v = String((d && d.voice) || "").trim().toLowerCase();
        return v === "aoede" ? "female" : "male";
    },

    getChannelActiveLevel(chKey) {
        const ch = this.channels[chKey];
        if (!ch) return 0;
        return (ch.isPlaying || ch.timer) ? (ch.level || 1) : 0;
    },

    getMaxActiveLevel() {
        return Math.max(this.getChannelActiveLevel("male"), this.getChannelActiveLevel("female"));
    },

    stopChannel(chKey) {
        const ch = this.channels[chKey];
        if (!ch) return;
        ch.token += 1;
        if (ch.timer) {
            clearTimeout(ch.timer);
            ch.timer = null;
        }
        if (ch.source) {
            try { ch.source.onended = null; } catch (e) {}
            try { ch.source.stop(); } catch (e) {}
            try { ch.source.disconnect(); } catch (e) {}
            ch.source = null;
        }
        if (ch.gain) {
            try { ch.gain.disconnect(); } catch (e) {}
            ch.gain = null;
        }
        ch.isPlaying = false;
        ch.level = 0;
    },

    stop(clearQueue = true) {
        if (clearQueue) {
            this.queuedClip = null;
        }
        this.stopChannel("male");
        this.stopChannel("female");
    },

    toggleMute() {
        this.enabled = !this.enabled;
        if (!this.enabled) {
            this.stop(true);
        }
        this.updateUI();
        playSFXPanned("beep.ogg", 0, 0.75);
        announceToPlayer(this.enabled ? "เปิดเสียงพากย์สด Esports แล้ว" : "ปิดเสียงพากย์สด Esports แล้ว", false);
        return this.enabled;
    },

    async handleIncoming(d) {
        if (!d || !d.sfx) return;
        if (d.room_id && d.room_id !== currentRoomId) return;
        if (!playerState || !playerState.is_spectator) return;
        if (!this.enabled) return;

        const newLevel = this.resolveLevel(d);
        const targetKey = this.resolveChannelKey(d);
        const otherKey = targetKey === "male" ? "female" : "male";
        const targetCurLevel = this.getChannelActiveLevel(targetKey);
        const otherCurLevel = this.getChannelActiveLevel(otherKey);
        const curMaxLevel = Math.max(targetCurLevel, otherCurLevel);
        let preempted = false;
        let isCoCastL2 = false;

        // ระบบจัดลำดับความสำคัญ 4 ระดับ + พากย์คู่สเตอริโอรับส่งใน Level 2:
        // - Level 4 (จบรอบ/แชมป์) -> ตัด Level 1, 2, 3 ทันที (ถ้าชน Level 4 ให้เข้าคิวต่อ)
        // - Level 3 (คำสั่งด่วนหัวหน้าทีม) -> ตัด Level 1 ทันที, แต่ถ้า Level 2 กำลังพูดอยู่ "ไม่ตัด" ให้รอ Level 2 จบแล้วพูดต่อ!
        // - Level 2 (ปะทะ/ชุบ/ล้ม) -> ตัด Level 1 ทันที, ถ้าชน Level 2 คนละนักพากย์ (ชายซ้าย <-> หญิงขวา) ให้พูดรับส่งพร้อมกันได้!
        if (curMaxLevel > 0) {
            if (newLevel === 4 && curMaxLevel < 4) {
                if (targetCurLevel > 0) this.stopChannel(targetKey);
                if (otherCurLevel > 0) this.stopChannel(otherKey);
                this.queuedClip = null;
                preempted = true;
            } else if (newLevel === 3 && curMaxLevel === 1) {
                if (targetCurLevel > 0) this.stopChannel(targetKey);
                if (otherCurLevel > 0) this.stopChannel(otherKey);
                this.queuedClip = null;
                preempted = true;
            } else if (newLevel === 3 && curMaxLevel === 2) {
                // รอให้ Level 2 พูดจบก่อนแล้วค่อยพูด Level 3 ต่อ (ไม่ทับคิว Level 4 หากมีรออยู่)
                const queuedLv = this.queuedClip ? this.resolveLevel(this.queuedClip) : 0;
                if (queuedLv < 4) {
                    this.queuedClip = Object.assign({}, d, { delay_ms: 140 });
                }
                return;
            } else if (newLevel === 2 && curMaxLevel === 1) {
                if (targetCurLevel > 0) this.stopChannel(targetKey);
                if (otherCurLevel > 0) this.stopChannel(otherKey);
                this.queuedClip = null;
                preempted = true;
            } else if (newLevel === 2 && curMaxLevel === 2 && targetCurLevel === 0 && otherCurLevel === 2) {
                // อีกเสียงหนึ่งว่างอยู่ -> อนุญาตให้พูดแทรกคู่กันแบบแยกซ้าย-ขวาได้ทันที!
                isCoCastL2 = true;
                const otherCh = this.channels[otherKey];
                if (otherCh && otherCh.gain && audioCtx) {
                    try {
                        otherCh.gain.gain.setTargetAtTime(0.48, audioCtx.currentTime, 0.06);
                    } catch (e) {}
                }
            } else if (newLevel === 4 && curMaxLevel === 4) {
                this.queuedClip = Object.assign({}, d, { delay_ms: 120 });
                return;
            } else {
                return;
            }
        }

        const ch = this.channels[targetKey];
        const myToken = ++ch.token;
        ch.level = newLevel;
        const delayMs = preempted ? 60 : (isCoCastL2 ? 120 : Math.max(0, Number(d.delay_ms) || 0));

        const playNow = async () => {
            ch.timer = null;
            if (myToken !== ch.token) return;
            if (!this.enabled || !playerState || !playerState.is_spectator) {
                ch.level = 0;
                return;
            }
            ensureAudioContext();
            if (!audioCtx) {
                ch.level = 0;
                return;
            }
            if (audioCtx.state === "suspended") {
                try { await audioCtx.resume(); } catch (e) {}
            }
            if (myToken !== ch.token) return;

            let buf = null;
            try {
                if (typeof audioLoader !== "undefined" && audioLoader && typeof audioLoader.load === "function") {
                    buf = await audioLoader.load(d.sfx);
                }
            } catch (e) {}
            if (!buf) {
                try {
                    const resp = await fetch(getAppUrl(`/api/audio/${encodeURI(d.sfx)}`));
                    if (resp.ok) {
                        const ab = await resp.arrayBuffer();
                        buf = await audioCtx.decodeAudioData(ab);
                    }
                } catch (e) {}
            }
            if (myToken !== ch.token) return;
            if (!buf || !this.enabled || !playerState || !playerState.is_spectator) {
                ch.level = 0;
                return;
            }

            // เคลียร์เสียงเก่าเฉพาะช่องตัวเองหากยังมีค้าง
            if (ch.source) {
                try { ch.source.onended = null; } catch (e) {}
                try { ch.source.stop(); } catch (e) {}
                try { ch.source.disconnect(); } catch (e) {}
                ch.source = null;
            }
            if (ch.gain) {
                try { ch.gain.disconnect(); } catch (e) {}
                ch.gain = null;
            }

            const src = audioCtx.createBufferSource();
            src.buffer = buf;
            const gain = audioCtx.createGain();
            const baseVol = Math.max(0.15, Math.min(1.0, Number(d.volume) || 0.65));
            const vol = isCoCastL2 ? Math.min(baseVol, 0.62) : baseVol;
            gain.gain.setValueAtTime(vol, audioCtx.currentTime);

            // แพนสเตอริโอเล็กน้อย: ชายซ้าย (-0.24) / หญิงขวา (+0.24) เพื่อให้เสียงไม่ทับกันและมีมิติเหมือนห้องส่งจริง
            if (typeof audioCtx.createStereoPanner === "function") {
                const panner = audioCtx.createStereoPanner();
                panner.pan.setValueAtTime(ch.pan, audioCtx.currentTime);
                src.connect(gain);
                gain.connect(panner);
                panner.connect(audioCtx.destination);
            } else {
                src.connect(gain);
                gain.connect(audioCtx.destination);
            }

            ch.source = src;
            ch.gain = gain;
            ch.level = newLevel;
            ch.isPlaying = true;

            src.onended = () => {
                if (ch.source === src) {
                    ch.source = null;
                    ch.gain = null;
                    ch.isPlaying = false;
                    ch.level = 0;
                    // คืนระดับเสียงอีกช่องหากกำลังพูดอยู่
                    const otherCh = this.channels[otherKey];
                    if (otherCh && otherCh.isPlaying && otherCh.gain && audioCtx) {
                        try {
                            otherCh.gain.gain.setTargetAtTime(0.65, audioCtx.currentTime, 0.08);
                        } catch (e) {}
                    }
                    if (this.queuedClip && this.getMaxActiveLevel() === 0 && this.enabled && playerState && playerState.is_spectator) {
                        const nextClip = this.queuedClip;
                        this.queuedClip = null;
                        this.handleIncoming(nextClip);
                    }
                }
            };
            try {
                src.start(0);
            } catch (e) {
                ch.isPlaying = false;
                ch.source = null;
                ch.gain = null;
                ch.level = 0;
            }
        };

        if (delayMs > 0) {
            if (ch.timer) clearTimeout(ch.timer);
            ch.timer = setTimeout(playNow, delayMs);
        } else {
            playNow();
        }
    }
};
window.toggleSpectatorCasterMute = () => casterVoiceSystem.toggleMute();

socket.on("caster_voice", (d) => {
    casterVoiceSystem.handleIncoming(d);
});

let currentTeamLeaders = { alpha: null, bravo: null };
let currentTeamOrders = {
    alpha: { order: "normal", label: "สถานการณ์ปกติ", issuer: "", target: "" },
    bravo: { order: "normal", label: "สถานการณ์ปกติ", issuer: "", target: "" }
};

socket.on("team_order_updated", (d) => {
    if (!d) return;
    if (d.room_id && d.room_id !== currentRoomId) return;
    if (d.team && d.order_info) {
        currentTeamOrders[d.team] = d.order_info;
    }
    if (playerState && !playerState.is_spectator && d.team === playerState.team) {
        if (d.msg) {
            pushChatMessage({ type: "team", text: d.msg });
            announceToPlayer(d.msg, false);
        }
        updateSquadBar();
    }
});

socket.on("team_order_result", (d) => {
    if (!d) return;
    if (!d.success) {
        playSFXPanned(d.sfx || "error_beep.ogg", 0, 0.85);
        if (d.msg) announceToPlayer(d.msg, false);
    }
});

socket.on("spatial_event", (d) => {
    if (!d) return;
    if (d.room_id && d.room_id !== currentRoomId) return;
    if (window.Tactical3DRenderer) {
        window.Tactical3DRenderer.handleSpatialEvent3D(d);
    }

    if (d.type === "player_disconnected") {
        playSFXPanned(d.sfx || "player_disconnected.wav", 0, 1.0);
        const msg = d.msg || `ทหาร ${d.actor} (${d.team_name || ''}) ขาดการติดต่อ (หลุดจากการเชื่อมต่อ)`;
        pushChatMessage({ type: "system", text: msg });
        announceToPlayer(msg, false);
        const pObj = otherPlayers.find(p => p.username === d.actor);
        if (pObj) pObj.online = false;
        drawRadarCanvas();
        return;
    }

    if (d.type === "player_reconnected") {
        playSFXPanned(d.sfx || "player_reconnected.wav", 0, 1.0);
        const msg = d.msg || `ทหาร ${d.actor} (${d.team_name || ''}) กลับเข้าสู่สนามรบอีกครั้ง!`;
        pushChatMessage({ type: "system", text: msg });
        announceToPlayer(msg, false);
        const pObj = otherPlayers.find(p => p.username === d.actor);
        if (pObj) {
            pObj.online = true;
            pObj.bot_takeover = false;
        }
        updateHUD();
        drawRadarCanvas();
        return;
    }

    if (d.type === "bot_takeover_started") {
        playSFXPanned(d.sfx || "radio.ogg", 0, 0.9);
        const msg = d.msg || `ทหาร ${d.actor} (${d.team_name || ''}) ขาดการติดต่อครบ 1 นาที — บอท AI เข้าควบคุมตัวละครแทนชั่วคราว`;
        pushChatMessage({ type: "system", text: msg });
        announceToPlayer(msg, false);
        const pObj = otherPlayers.find(p => p.username === d.actor);
        if (pObj) {
            pObj.online = false;
            pObj.bot_takeover = true;
        }
        updateHUD();
        drawRadarCanvas();
        return;
    }

    if (d.type === "bot_takeover_released") {
        playSFXPanned(d.sfx || "player_reconnected.wav", 0, 1.0);
        const msg = d.msg || `ทหาร ${d.actor} (${d.team_name || ''}) กลับเข้าควบคุมตัวละครด้วยตนเองแล้ว (ยกเลิกบอท AI ควบคุมแทน)`;
        pushChatMessage({ type: "system", text: msg });
        announceToPlayer(msg, false);
        if (playerState && d.actor === playerState.username) {
            playerState.bot_takeover = false;
            if (typeof d.x === "number") playerState.x = d.x;
            if (typeof d.y === "number") playerState.y = d.y;
            if (typeof d.angle === "number") playerState.angle = d.angle;
            if (window.Tactical3DRenderer) {
                if (typeof window.Tactical3DRenderer.updatePlayerCoords === "function") {
                    try { window.Tactical3DRenderer.updatePlayerCoords(playerState.x, playerState.y); } catch (e) {}
                }
                if (typeof window.Tactical3DRenderer.updatePlayerAngle === "function") {
                    try { window.Tactical3DRenderer.updatePlayerAngle(playerState.angle); } catch (e) {}
                }
            }
        } else {
            const pObj = otherPlayers.find(p => p.username === d.actor);
            if (pObj) {
                pObj.online = true;
                pObj.bot_takeover = false;
            }
        }
        updateHUD();
        drawRadarCanvas();
        return;
    }

    if (d.type === "player_joined" || d.type === "join") {
        const actorName = String(d.actor || "").trim();
        const myCurName = String((playerState && playerState.username) || getCurrentUsername() || "").trim();
        if (actorName && myCurName && actorName.toLowerCase() === myCurName.toLowerCase()) {
            return;
        }
        window._recentJoinAnnounceTs = window._recentJoinAnnounceTs || {};
        const dedupeKey = `${currentRoomId}|${actorName.toLowerCase()}`;
        const nowTs = Date.now();
        if (actorName && (nowTs - (window._recentJoinAnnounceTs[dedupeKey] || 0)) < 7500) {
            return;
        }
        if (actorName) window._recentJoinAnnounceTs[dedupeKey] = nowTs;
        playSFXPanned(d.sfx || "online.ogg", 0, 1.0);
        const joinMsg = d.msg || `ทหาร ${actorName} ได้เข้าร่วมสมรภูมิแล้ว!`;
        pushChatMessage({ type: "system", text: joinMsg });
        announceToPlayer(joinMsg, false);
        fetch(getAppUrl("/api/init_state?room_id=" + encodeURIComponent(currentRoomId) + "&username=" + encodeURIComponent(currentUsername)))
            .then(res => res.json())
            .then(st => {
                if (st.status === "success") {
                    otherPlayers = st.other_players || [];
                    window.otherPlayers = otherPlayers;
                    updateWaitingBanner(st.room_name);
                    updateHUD();
                    drawRadarCanvas();
                }
            }).catch(() => {});
        return;
    }

    if (d.type === "player_left") {
        playSFXPanned(d.sfx || "offline.ogg", 0, 1.0);
        const leftMsg = d.msg || `ทหาร ${d.actor} ออกจากสมรภูมิแล้ว`;
        pushChatMessage({ type: "system", text: leftMsg });
        announceToPlayer(leftMsg, false);
        otherPlayers = otherPlayers.filter(p => p.username !== d.actor);
        window.otherPlayers = otherPlayers;
        updateWaitingBanner();
        updateHUD();
        drawRadarCanvas();
        return;
    }

    if (d.type === "room_disbanded" || d.event === "room_disbanded") {
        playSFXPanned("offline.ogg", 0, 1.0);
        announceToPlayer(d.msg || "ห้องสมรภูมินี้ถูกยกเลิกแล้ว กำลังกลับสู่ห้องบัญชาการทหาร");
        setTimeout(() => {
            switchMapRoom("command_hq");
        }, 1200);
        return;
    }
    const myName = (playerState && playerState.username) || getCurrentUsername() || window.MY_USERNAME;
    const isVictimMe = (d.victim === myName || (playerState && d.victim === playerState.username) || d.victim === window.MY_USERNAME);

    if (d.type === "player_damaged" && isVictimMe) {
        playerState.hp = d.hp;
        playerState.max_hp = d.max_hp;
        playSFXPanned(d.sfx || "revolverhit.ogg", 0, 1.0);
        const vig = document.getElementById("viewport-damage-vignette");
        if (vig) {
            vig.style.boxShadow = "inset 0 0 65px rgba(239, 68, 68, 0.85)";
            setTimeout(() => {
                if (playerState.alive) vig.style.boxShadow = "none";
            }, 320);
        }
        announceToPlayer(`คุณถูกทหาร ${d.attacker} โจมตี เสียเลือด ${d.damage} หน่วย! เหลือเลือด HP ${d.hp} ทับ ${d.max_hp}`);
        updateHUD();
        return;
    }

    if (d.type === "player_downed") {
        const victimP = otherPlayers.find(p => p.username === d.victim);
        if (victimP) {
            victimP.alive = false;
            victimP.hp = 0;
            victimP.x = d.x;
            victimP.y = d.y;
            victimP.downed_at = Date.now() / 1000;
            victimP.revive_wait_sec = 60;
            victimP.revive_ready = false;
        }
        if (isVictimMe) {
            playerState.hp = 0;
            playerState.alive = false;
        }
        syncDownedBeeSwarms();
        if (d.x !== undefined && d.y !== undefined && typeof pushRadarSoundBlip === "function") {
            pushRadarSoundBlip(d.x, d.y, d.attacker, "downed");
        }
        if (d.is_first_blood && d.attacker) {
            const fbMsg = `⚡ First Blood! ทหาร ${d.attacker} สังหารเปิดเกมส์แรกของแมตช์!`;
            pushChatMessage({ type: "system", text: fbMsg });
        }

        const downedMsg = isVictimMe
            ? `คุณถูก ${d.attacker} ยิงล้มลงหมดสติที่พิกัด (${d.x}, ${d.y})! รอเพื่อนร่วมทีมมาชุบชีวิต`
            : `${d.attacker || 'ศัตรู'} ยิงทหาร ${d.victim} ล้มลงที่พิกัด (${d.x}, ${d.y})!`;
        pushChatMessage({ type: "system", text: downedMsg });

        if (isVictimMe) {
            playerState.hp = 0;
            playerState.alive = false;
            setUnconsciousAudioEffect(true);
            const vig = document.getElementById("viewport-damage-vignette");
            if (vig) {
                vig.style.boxShadow = "inset 0 0 110px rgba(153, 27, 27, 0.92)";
                vig.style.background = "rgba(15, 23, 42, 0.55)";
            }
            const nowTs = Date.now();
            if (nowTs - lastSelfDeathSfxTs > 900) {
                lastSelfDeathSfxTs = nowTs;
                playSFXPanned(pickClientDeathSfx(d.death_sfx), 0, 1.0);
            }
            announceToPlayer(downedMsg, false);
            updateHUD();
            drawRadarCanvas();
            return;
        }
        if (playerState.is_spectator) {
            recordSpectatorClash(d.x, d.y, d.attacker || d.victim, false);
            let sp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, 120.0);
            playSFXPanned(pickClientDeathSfx(d.death_sfx), sp.pan, Math.max(0.50, sp.vol));
            const { alpha: spA, bravo: spB } = getSpectatorSortedTeams();
            const aAliveNow = spA.filter(p => p.alive !== false && (p.hp || 0) > 0).length;
            const bAliveNow = spB.filter(p => p.alive !== false && (p.hp || 0) > 0).length;
            const vTeamTh = d.victim_team === "bravo" ? "ผู้ก่อการร้าย" : "หน่วยรบพิเศษ";
            const specDownMsg = `${d.attacker || 'ฝ่ายตรงข้าม'} ยิง ${d.victim} (${vTeamTh}) ล้มลงที่พิกัด (${d.x}, ${d.y}) เหลือรอด ทหาร ${aAliveNow} ต่อ ${bAliveNow} ผู้ก่อการร้าย`;
            announceToPlayer(specDownMsg, false);
            updateHUD();
            drawRadarCanvas();
            return;
        }
        // 1. หากเพื่อนในทีมเราตาย ให้เล่นเสียงร้อง m_death แบบ 3 มิติพร้อมบอกพิกัดทันที!
        if (d.victim_team === playerState.team) {
            let sp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, 120.0);
            playSFXPanned(pickClientDeathSfx(d.death_sfx), sp.pan, Math.max(0.55, sp.vol));
            const relSteps = formatRelativeSteps(d.x, d.y);
            announceToPlayer(`เพื่อนร่วมทีม ${d.victim} ล้มลงที่พิกัด (${d.x}, ${d.y}) [${relSteps}]!`, false);
            updateHUD();
            drawRadarCanvas();
            return;
        }
        // 2. หากฝ่ายตรงข้ามล้ม ให้ได้ยินเสียงร้อง m_death แบบ 3 มิติตามระยะและทิศทางด้วย!
        let enemySp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, 85.0);
        if (enemySp.vol > 0.05) {
            playSFXPanned(pickClientDeathSfx(d.death_sfx), enemySp.pan, Math.max(0.35, enemySp.vol));
        }
        updateHUD();
        drawRadarCanvas();
        return;
    }

    if (d.type === "player_revived") {
        const revivedList = Array.isArray(d.revived_list) ? d.revived_list : [];
        revivedList.forEach(name => {
            const mate = otherPlayers.find(p => p.username === name);
            if (mate) {
                mate.alive = true;
                mate.hp = Math.round((mate.max_hp || 1000) * 0.70);
                mate.x = d.x;
                mate.y = d.y;
            }
            stopDownedBeeLoop(name, false);
        });
        const revivedNames = revivedList.join(", ");
        const isMeRevived = revivedList.includes(myName) || (playerState && revivedList.includes(playerState.username)) || revivedList.includes(window.MY_USERNAME);
        if (isMeRevived) {
            playerState.alive = true;
            playerState.hp = Math.round((playerState.max_hp || 1000) * 0.70);
            stopDownedBeeLoop(playerState.username || myName, false);
        }
        syncDownedBeeSwarms();
        const revMsg = isMeRevived
            ? `ทหาร ${d.reviver} ชุบชีวิตคุณที่พิกัด (${d.x}, ${d.y}) สำเร็จ!`
            : `ทหาร ${d.reviver} ชุบชีวิตเพื่อนร่วมทีม ${revivedNames} ที่พิกัด (${d.x}, ${d.y}) สำเร็จ!`;
        pushChatMessage({ type: "system", text: revMsg });

        if (playerState.is_spectator) {
            recordSpectatorClash(d.x, d.y, d.reviver || revivedNames, false);
            let sp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, 120.0);
            playSFXPanned("revive.ogg", sp.pan, Math.max(0.55, sp.vol));
            const specRevMsg = `${d.reviver} ชุบชีวิต ${revivedNames} สำเร็จที่พิกัด (${d.x}, ${d.y})`;
            announceToPlayer(specRevMsg, false);
            updateHUD();
            drawRadarCanvas();
            return;
        }
        if (isMeRevived) {
            playerState.alive = true;
            playerState.hp = Math.round((playerState.max_hp || 1000) * 0.70);
            setUnconsciousAudioEffect(false);
            const vig = document.getElementById("viewport-damage-vignette");
            if (vig) {
                vig.style.boxShadow = "none";
                vig.style.background = "transparent";
            }
            playSFXPanned("revive.ogg", 0, 1.0);
            announceToPlayer(revMsg, false);
            updateHUD();
            drawRadarCanvas();
            return;
        }
        // 2. เพื่อนในทีมเราคนไหนโดนชุบชีวิตขึ้นมา ให้เล่นเสียง revive.ogg พร้อมแจ้งว่าใครไปชุบชีวิต!
        if (!d.reviver_team || d.reviver_team === playerState.team) {
            let sp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, 120.0);
            playSFXPanned("revive.ogg", sp.pan, Math.max(0.60, sp.vol));
            announceToPlayer(revMsg, false);
            updateHUD();
            drawRadarCanvas();
            return;
        }
    }

    // 3. หากมีทีมใดทีมหนึ่งชนะรอบ หรือจบครบ 5 รอบ (ห้ามประมวลผลในห้องบัญชาการทหารเด็ดขาด!)
    if (d.type === "round_victory") {
        if (currentRoomId === "command_hq" || currentRoomId === "default" || d.room_id === "command_hq" || d.room_id === "default") return;
        syncRoundLockoutFromPayload(d, { forceRoundOver: true });
        stopAllTouchAndAutoLoops();
        stopAllDownedBeeLoops(true);

        if (d.is_match_over || d.match_over) {
            hideRoundTransitionBanner();
            showMatchSummaryModal(d);
        } else {
            showRoundTransitionBanner(d);
        }
        updateHUD();
        drawRadarCanvas();
        return;
    }

    if (d.type === "round_started") {
        if (currentRoomId === "command_hq" || currentRoomId === "default" || d.room_id === "command_hq" || d.room_id === "default") return;
        currentRoomStatus = "playing";
        stopAllDownedBeeLoops(true);
        syncRoundLockoutFromPayload({
            round_num: d.round_num,
            max_rounds: d.max_rounds,
            alpha_wins: d.alpha_wins,
            bravo_wins: d.bravo_wins,
            round_over: false,
            match_over: false,
            next_round_at: 0,
            round_remaining_sec: 0
        });
        updateWaitingBanner();
        hideVictoryModal();
        hideRoundTransitionBanner();
        closeMenu(true);
        const myName = (playerState && playerState.username) || getCurrentUsername();
        if (d.sync_all_players) {
            const allList = Object.values(d.sync_all_players);
            otherPlayers = allList.filter(p => p.username !== myName && !p.is_spectator);
            window.otherPlayers = otherPlayers;

            const me = d.sync_all_players[myName] || allList.find(p => p.username === myName || (p.username && myName && p.username.toLowerCase() === myName.toLowerCase()));
            if (playerState && playerState.is_spectator) {
                spectatorViewState.lastAction = null;
                spectatorViewState.lastClashAnnounceTs = 0;
                syncSpectatorPose();
                updateHUD();
                drawRadarCanvas();
            } else if (me) {
                playerState.x = me.x;
                playerState.y = me.y;
                playerState.angle = me.angle;
                playerState.hp = me.hp;
                playerState.max_hp = me.max_hp;
                playerState.alive = me.alive;
                playerState.team = me.team;
                if (me.team_name) playerState.team_name = me.team_name;
                if (me.slots) playerState.slots = me.slots;
                if (me.blood_bags !== undefined) playerState.blood_bags = me.blood_bags;
                window.playerState = playerState;
                setUnconsciousAudioEffect(playerState.alive === false);
                if (window.Tactical3DRenderer) {
                    if (typeof window.Tactical3DRenderer.resetMapState === "function") {
                        window.Tactical3DRenderer.resetMapState(playerState.x, playerState.y, playerState.angle);
                    }
                    if (typeof window.Tactical3DRenderer.updatePlayerCoords === "function") {
                        window.Tactical3DRenderer.updatePlayerCoords(playerState.x, playerState.y);
                    }
                    if (typeof window.Tactical3DRenderer.updatePlayerAngle === "function") {
                        window.Tactical3DRenderer.updatePlayerAngle(playerState.angle);
                    }
                }
                const t = mapGridLookup.get(`${playerState.x},${playerState.y}`);
                if (t) {
                    currentTileDesc = t.description;
                    currentTileWhere = t.where;
                }
                updateHUD();
                drawRadarCanvas();
            }
        }
        // เล่นเสียงเริ่มรอบใหม่ (round_start.wav หรือ d.sfx) พร้อมป้องกันเล่นซ้ำจาก match_started
        const nowTs = Date.now();
        const rNum = d.round_num || matchSummary.round_num || 1;
        const maxR = d.max_rounds || matchSummary.max_rounds || 5;
        const aWins = d.alpha_wins !== undefined ? d.alpha_wins : (matchSummary.alpha_wins || 0);
        const bWins = d.bravo_wins !== undefined ? d.bravo_wins : (matchSummary.bravo_wins || 0);
        const startMsg = d.msg || `เริ่มการแข่งขันรอบที่ ${rNum} จาก ${maxR} รอบ! สกอร์ รบพิเศษ ${aWins} ต่อ ${bWins} ผู้ก่อการร้าย! ประจำตำแหน่ง!`;

        if (rNum > 1 || (nowTs - lastMatchStartTs > 1500)) {
            lastMatchStartTs = nowTs;
            playSFXPanned(d.sfx || "round_start.wav", 0, 1.0);
            pushChatMessage({ type: "system", text: startMsg });

            // หน่วงเวลาเล็กน้อยเพื่อให้ DOM ปิดโมดอลและแบนเนอร์สนิท ก่อนที่ Screen Reader จะเปล่งเสียง
            setTimeout(() => {
                announceToPlayer(startMsg, false);
                focusGameStage();
            }, 80);
        } else {
            focusGameStage();
        }
        return;
    }

    // 4. เมื่อผู้เล่น/บอท เลเวลเพิ่ม เล่นเสียง level.ogg พร้อมประกาศ
    if (d.type === "level_up") {
        const lvlMsg = d.msg || ` ระดับเลเวลอัป! ทหาร ${d.actor} เลื่อนขั้นเป็นเลเวล ${d.level} แล้ว!`;
        pushChatMessage({ type: "system", text: lvlMsg });
        if (d.actor === playerState.username) {
            playerState.level = d.level;
            playSFXPanned("level.ogg", 0, 1.0);
            announceToPlayer(d.msg || ` ระดับเลเวลอัป! คุณเลื่อนขั้นเป็นเลเวล ${d.level} แล้ว!`, false);
            updateHUD();
            drawRadarCanvas();
            return;
        } else {
            const sp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, 90.0);
            if (sp.vol > 0) {
                playSFXPanned("level.ogg", sp.pan, Math.max(0.45, sp.vol));
            }
            if (d.msg) announceToPlayer(d.msg, false);
            return;
        }
    }

    // 5. เมื่อมีคนใช้ถุงเลือดฟื้นฟูเลือด
    if (d.type === "heal") {
        if (d.actor === playerState.username) {
            // ดำเนินการใน blood_bag_used แล้ว
            return;
        }
        const sp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, 45.0);
        if (sp.vol > 0) {
            playSFXPanned("syringe.ogg", sp.pan, sp.vol);
        }
        if (d.msg) announceToPlayer(d.msg);
        return;
    }

    // 6. เมื่อมีคนเก็บถุงเลือดบนพื้น
    if (d.type === "pickup_bag") {
        if (d.actor === playerState.username) {
            playerState.blood_bags = (playerState.blood_bags || 0) + (d.amount || 1);
            playSFXPanned("getbag.ogg", 0, 1.0);
            if (d.msg) announceToPlayer(d.msg);
            updateHUD();
            drawRadarCanvas();
            return;
        } else {
            const sp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, 35.0);
            if (sp.vol > 0) {
                playSFXPanned("getbag.ogg", sp.pan, sp.vol);
            }
            if (d.msg) announceToPlayer(d.msg);
            return;
        }
    }

    if (d.sfx && d.x !== undefined && d.y !== undefined) {
        if (playerState && playerState.is_spectator && d.type === "gunshot") {
            recordSpectatorClash(d.x, d.y, d.actor || "", true);
        }
        const maxHearDist = (d.type === "footstep") ? 28.0 : (playerState && playerState.is_spectator ? 70.0 : 45.0);
        let sp = calculateSpatialPanVol(d.x, d.y, playerState.x, playerState.y, playerState.angle, maxHearDist);
        if (sp.vol > 0) {
            playSFXPanned(d.sfx, sp.pan, sp.vol);
        }
        // Fog of War Fair Play: เมื่อมีเสียงยิงปืนของศัตรู/ผู้เล่นอื่นในระยะได้ยิน ให้ขึ้นคลื่นเรดาร์เสียงชั่วคราว (แบบ PUBG Mobile)
        const isGunfire = (d.type === "fire" || d.type === "shot" || d.type === "bot_fire" || d.type === "combat" || (d.sfx && String(d.sfx).toLowerCase().includes("fire")));
        if (isGunfire && d.actor !== playerState.username && typeof pushRadarSoundBlip === "function") {
            pushRadarSoundBlip(d.x, d.y, d.actor, "shot");
        }
    }
    if (d.msg) {
        announceToPlayer(d.msg);
    }
});

socket.on("blood_bag_used", (d) => {
    if (!d) return;
    if (d.success || (d.success !== false && d.healed > 0)) {
        if (d.hp !== undefined) playerState.hp = d.hp;
        if (d.max_hp !== undefined) playerState.max_hp = d.max_hp;
        if (d.blood_bags !== undefined) playerState.blood_bags = d.blood_bags;
        playSFXPanned(d.sfx || "syringe.ogg", 0, 1.0);
        if (d.msg) announceToPlayer(d.msg);
        updateHUD();
        drawRadarCanvas();
    } else {
        playSFXPanned(d.sfx || "error_beep.ogg", 0, 0.8);
        if (d.msg) announceToPlayer(d.msg);
    }
});

socket.on("item_pickup_result", (d) => {
    if (!d) return;
    if (d.type === "blood_bag") {
        if (d.blood_bags !== undefined) playerState.blood_bags = d.blood_bags;
        playSFXPanned(d.sfx || "getbag.ogg", 0, 1.0);
        if (d.msg) announceToPlayer(d.msg);
        updateHUD();
        drawRadarCanvas();
    }
});

socket.on("chat_broadcast", (d) => {
    if (!d) return;
    // ช่อง "โลก" (global) รับได้จากผู้เล่นทุกห้องทั้งเกมส์; ช่อง "พื้นที่" และ "ทีม" รับเฉพาะห้องปัจจุบัน
    if (d.channel !== "global" && d.room_id && d.room_id !== currentRoomId) return;
    if (d.channel === "team" && (playerState.is_spectator || (d.team && d.team !== playerState.team))) {
        return;
    }
    const shortType = d.channel || "team";
    const sfxFile = d.sfx || (shortType === "team" ? "chat_team.ogg" : (shortType === "map" ? "chat_map.ogg" : "chat.ogg"));
    playSFXPanned(sfxFile, 0, 0.85);
    const prefix = shortType === "team" ? "team" : (shortType === "global" ? "โลก" : (shortType === "map" ? "พื้นที่" : "ระบบ"));
    const formatted = d.formatted || `${prefix} ${d.sender_user || d.sender}: ${d.message}`;
    pushChatMessage({
        id: d.id,
        type: shortType,
        sender: d.sender_user || d.sender,
        message: d.message,
        text: formatted,
        time: d.time || ""
    });
    announceToPlayer(formatted, false);
});

// ==========================================
//  ช่องพิมพ์ข้อความ (ปุ่ม /)
// ==========================================
function openChatForm() {
    const formBox = document.getElementById("chat-form-container");
    const inputEl = document.getElementById("chat-input");
    const labelEl = document.getElementById("chat-channel-label");
    if (!formBox || !inputEl) return;
    currentMode = "chat";
    formBox.style.display = "block";
    inputEl.value = "";
    const curShort = (typeof SEND_CHANNEL_SHORT !== "undefined" && SEND_CHANNEL_SHORT[activeSendChannel]) ? SEND_CHANNEL_SHORT[activeSendChannel] : "ทีม";
    if (labelEl) {
        labelEl.innerText = `พิมพ์ข้อความ [ช่อง: ${curShort}] (กด \\ เพื่อสลับช่อง):`;
    }
    inputEl.placeholder = `พิมพ์ข้อความเข้าช่อง ${curShort}...`;
    inputEl.setAttribute("aria-label", `พิมพ์ข้อความเข้าช่อง ${curShort} (กด Enter ส่ง, Escape ยกเลิก, \\ สลับช่อง)`);
    setTimeout(() => {
        inputEl.focus();
    }, 20);
}
window.openChatForm = openChatForm;

function closeChatForm(silent = false) {
    const formBox = document.getElementById("chat-form-container");
    const inputEl = document.getElementById("chat-input");
    if (inputEl) inputEl.blur();
    if (formBox) formBox.style.display = "none";
    currentMode = "map";
    setTimeout(() => focusGameStage(), 20);
    if (!silent) {
        announceToPlayer("ปิดช่องพิมพ์ข้อความ", false);
    }
}
window.closeChatForm = closeChatForm;

function submitChatForm() {
    const inputEl = document.getElementById("chat-input");
    const msg = inputEl ? inputEl.value.trim() : "";
    if (msg) {
        socket.emit("send_chat", {
            room_id: currentRoomId,
            username: getCurrentUsername(),
            channel: activeSendChannel,
            message: msg
        });
    }
    closeChatForm(true);
}
window.submitChatForm = submitChatForm;

// ==========================================
//  REAL-TIME 3D & TEAM VOICE STREAMING (กด G ค้างเพื่อพูด - 24,000 Hz PCM)
// ==========================================
const VOICE_WORKLET_CODE = `
class VoiceStreamProcessor extends AudioWorkletProcessor {
    constructor() {
        super();
        this.buffer = new Int16Array(2400);
        this.bufferIndex = 0;
        this.inRate = sampleRate || 48000;
        this.ratio = this.inRate / 24000.0;
        this.phase = 0.0;
        this.lastInSample = 0.0;
    }
    process(inputs, outputs, parameters) {
        const input = inputs[0];
        if (!input || !input[0] || input[0].length === 0) return true;
        const channelData = input[0];
        const inLen = channelData.length;
        let pos = this.phase;
        while (pos < inLen) {
            let idx = Math.floor(pos);
            let frac = pos - idx;
            let s0 = (idx < inLen) ? channelData[idx] : this.lastInSample;
            let s1 = (idx + 1 < inLen) ? channelData[idx + 1] : s0;
            let interpolated = s0 + frac * (s1 - s0);
            let s = interpolated * 2.0;
            if (s > 0.85) s = 0.85 + (s - 0.85) * 0.25;
            else if (s < -0.85) s = -0.85 + (s + 0.85) * 0.25;
            s = Math.max(-0.99, Math.min(0.99, s));
            this.buffer[this.bufferIndex++] = s < 0 ? (s * 0x8000) : (s * 0x7FFF);
            if (this.bufferIndex >= 2400) {
                const chunk = this.buffer.slice(0, 2400);
                this.port.postMessage(chunk.buffer, [chunk.buffer]);
                this.bufferIndex = 0;
            }
            pos += this.ratio;
        }
        this.phase = pos - inLen;
        this.lastInSample = channelData[inLen - 1];
        return true;
    }
}
registerProcessor('voice-stream-processor', VoiceStreamProcessor);
`;

let isVoiceWorkletLoaded = false;
let voiceWorkletLoadingPromise = null;

async function ensureVoiceWorklet() {
    if (isVoiceWorkletLoaded) return true;
    if (!audioCtx || !audioCtx.audioWorklet) return false;
    if (voiceWorkletLoadingPromise) return voiceWorkletLoadingPromise;

    voiceWorkletLoadingPromise = (async () => {
        try {
            const staticUrl = getAppUrl("/static/js/voice_worklet.js");
            await audioCtx.audioWorklet.addModule(staticUrl);
            isVoiceWorkletLoaded = true;
            return true;
        } catch (e1) {
            console.warn("Direct static voice worklet load failed, trying blob:", e1);
        }
        try {
            const blob = new Blob([VOICE_WORKLET_CODE], { type: "application/javascript" });
            const url = URL.createObjectURL(blob);
            await audioCtx.audioWorklet.addModule(url);
            isVoiceWorkletLoaded = true;
            return true;
        } catch (err) {
            console.warn("AudioWorklet loading failed, will use ScriptProcessor fallback:", err);
            isVoiceWorkletLoaded = false;
            return false;
        } finally {
            voiceWorkletLoadingPromise = null;
        }
    })();

    return voiceWorkletLoadingPromise;
}

let liveMicStream = null;
let isRecording = false;
let liveStreamId = null;
let liveMicProcessor = null;
let liveMicWorkletNode = null;
let liveMicSource = null;
let liveMicMuteGain = null;

window.currentVoiceChannel = "team"; // ค่าเริ่มต้น: วิทยุสื่อสารภายในทีม (ส่งเฉพาะเพื่อนร่วมทีม)
window.isVoiceLoopbackTest = false;
window.isVoiceMicLocked = false;
let voiceKeepAliveSource = null;
const activeVoiceSpeakers = new Map(); // stream_id -> { sender, channel, lastTs }

function ensureMobileAudioClock() {
    if (!audioCtx || voiceKeepAliveSource) return;
    try {
        if (typeof audioCtx.createConstantSource === "function") {
            voiceKeepAliveSource = audioCtx.createConstantSource();
            voiceKeepAliveSource.offset.value = 0.0001;
            voiceKeepAliveSource.connect(audioCtx.destination);
            voiceKeepAliveSource.start();
        }
    } catch (e) {}
}

function unlockMobileAudio() {
    if (typeof audioCtx !== "undefined" && audioCtx) {
        if (audioCtx.state === "suspended") {
            audioCtx.resume().catch(() => {});
        }
        try {
            if (!window._audioUnlocked) {
                const b = audioCtx.createBuffer(1, 1, 22050);
                const s = audioCtx.createBufferSource();
                s.buffer = b;
                s.connect(audioCtx.destination);
                s.start(0);
                window._audioUnlocked = true;
            }
        } catch (e) {}
    }
}
["touchstart", "touchend", "click", "keydown"].forEach((evt) => {
    document.addEventListener(evt, unlockMobileAudio, { passive: true, capture: true });
});

function updateVoiceChannelButtonsUI() {
    const ch = (window.currentVoiceChannel === "map") ? "map" : "team";
    window.currentVoiceChannel = ch;
    const shortLabels = {
        team: "📢 ทีม",
        map: "📢 พื้นที่ 3D"
    };
    const fullLabels = {
        team: "ทีม (เฉพาะเพื่อนร่วมทีม)",
        map: "พื้นที่ (เสียง 3 มิติตามระยะ)"
    };
    const shortTxt = shortLabels[ch] || "📢 ทีม";
    const fullTxt = fullLabels[ch] || fullLabels.team;
    ["sighted-voice-ch-label", "hud-voice-ch-label", "blind-voice-ch-label"].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.textContent = shortTxt;
    });
    ["sighted-voice-ch-btn", "hud-voice-ch-btn", "blind-voice-ch-btn"].forEach((id) => {
        const el = document.getElementById(id);
        if (el) {
            el.setAttribute("title", `ช่องพูดไมค์: ${fullTxt} (กด Shift+G สลับช่อง)`);
            el.setAttribute("aria-label", `ช่องพูดไมค์ปัจจุบัน: ${fullTxt} แตะเพื่อสลับช่อง`);
        }
    });
}

function updateMicButtonsUI(active) {
    const isLocked = Boolean(window.isVoiceMicLocked && active);
    document.querySelectorAll(".mic-talk-btn").forEach((btn) => {
        btn.classList.toggle("recording-active", Boolean(active));
        btn.classList.toggle("mic-locked", isLocked);
        const lbl = btn.querySelector(".mic-label");
        if (active) {
            const statusTxt = isLocked ? "🔒 ไมค์ค้าง" : "🔴 กำลังพูด";
            if (lbl) {
                if (!lbl.getAttribute("data-original-text")) {
                    lbl.setAttribute("data-original-text", lbl.textContent.trim());
                }
                lbl.textContent = statusTxt;
            } else {
                btn.textContent = statusTxt;
            }
        } else {
            if (lbl && lbl.getAttribute("data-original-text")) {
                lbl.textContent = lbl.getAttribute("data-original-text");
            } else if (!lbl) {
                btn.textContent = "🎙️ ไมค์";
            }
        }
    });
    const latchBtn = document.getElementById("blind-ptt-latch-btn");
    if (latchBtn) {
        latchBtn.classList.toggle("recording", isLocked);
        latchBtn.innerText = isLocked
            ? " ไมค์เปิดค้างอยู่ (แตะเพื่อปิดไมค์)"
            : " แตะเปิดไมค์ค้าง: ปิดอยู่";
    }
}

function renderVoiceSpeakingIndicator() {
    const el = document.getElementById("voice-speaking-indicator");
    if (!el) return;
    const now = Date.now();
    for (const [sid, info] of activeVoiceSpeakers.entries()) {
        if (now - info.lastTs > 1800) {
            activeVoiceSpeakers.delete(sid);
        }
    }
    const list = Array.from(activeVoiceSpeakers.values());
    if (list.length === 0) {
        el.style.display = "none";
        el.textContent = "";
        return;
    }
    const chTag = { team: "ทีม", map: "พื้นที่ 3D" };
    el.textContent = "🎙️ " + list.map((s) => `${s.sender} [${chTag[s.channel] || "ทีม"}]`).join(" • ");
    el.style.display = "inline-flex";
}

setInterval(renderVoiceSpeakingIndicator, 600);

window.toggleVoiceLoopbackTest = function () {
    window.isVoiceLoopbackTest = !window.isVoiceLoopbackTest;
    const msg = window.isVoiceLoopbackTest
        ? "เปิดระบบทดสอบฟังเสียงไมค์ตัวเอง (กด G ค้างเพื่อพูดและฟังเสียงตัวเอง)"
        : "ปิดระบบทดสอบฟังเสียงไมค์ตัวเอง";
    playSFXPanned("beep.ogg", 0, 0.8);
    announceToPlayer(msg);
    return window.isVoiceLoopbackTest;
};

window.toggleVoiceMicLock = function () {
    const ch = (window.currentVoiceChannel === "map") ? "map" : "team";
    window.isVoiceMicLocked = !window.isVoiceMicLocked;
    if (window.isVoiceMicLocked) {
        if (!isRecording) {
            window.startVoiceRecording();
        }
        const chLabels = { team: "ทีม", map: "พื้นที่ (3D)" };
        const msg = `เปิดไมค์ค้างแล้ว ช่อง: ${chLabels[ch] || "ทีม"} (กด Alt+G เพื่อปิด)`;
        playSFXPanned("beep.ogg", 0, 0.8);
        announceToPlayer(msg, false);
        updateMicButtonsUI(true);
        return true;
    } else {
        if (isRecording) {
            window.stopVoiceRecording();
        }
        playSFXPanned("beep.ogg", 0, 0.8);
        announceToPlayer("ปิดไมค์ค้างแล้ว", false);
        updateMicButtonsUI(false);
        return false;
    }
};

window.cycleVoiceChannel = function () {
    const order = ["team", "map"];
    let idx = order.indexOf(window.currentVoiceChannel || "team");
    window.currentVoiceChannel = order[(idx + 1) % order.length];
    const labels = {
        team: "ทีม (ได้ยินเฉพาะเพื่อนร่วมทีม)",
        map: "พื้นที่ (เสียง 3 มิติตามระยะในห้องนี้)"
    };
    updateVoiceChannelButtonsUI();
    playSFXPanned("beep.ogg", 0, 0.8);
    announceToPlayer(`เปลี่ยนช่องพูดไมค์เป็น: ${labels[window.currentVoiceChannel]}`, false);
    return window.currentVoiceChannel;
};

let isMicDelegationInit = false;
let micTouchStartTime = 0;
let isMicTouchActive = false;
let micMousePressStartTime = 0;

function initMicButtonEvents() {
    if (isMicDelegationInit) return;
    isMicDelegationInit = true;

    const getMicBtn = (el) => {
        if (!el) return null;
        if (el.classList && el.classList.contains("mic-talk-btn")) return el;
        return el.closest ? el.closest(".mic-talk-btn") : null;
    };

    document.addEventListener("touchstart", (e) => {
        const btn = getMicBtn(e.target);
        if (!btn) return;
        ensureAudioContext();
        if (audioCtx && audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
        micTouchStartTime = Date.now();
        isMicTouchActive = true;
        if (e.cancelable) e.preventDefault();
        vibrateHaptic(25);
        if (isRecording) {
            window.isVoiceMicLocked = false;
            window.stopVoiceRecording();
        } else {
            window.startVoiceRecording();
        }
    }, { passive: false });

    const endMicTouch = (e) => {
        const btn = getMicBtn(e.target);
        if (!btn && !isMicTouchActive) return;
        isMicTouchActive = false;
        const duration = Date.now() - micTouchStartTime;
        if (e.cancelable) e.preventDefault();
        if (duration >= 400 && isRecording && !window.isVoiceMicLocked) {
            window.stopVoiceRecording();
        } else if (duration < 400 && isRecording) {
            window.isVoiceMicLocked = true;
            updateMicButtonsUI(true);
        }
    };
    document.addEventListener("touchend", endMicTouch, { passive: false });
    document.addEventListener("touchcancel", endMicTouch, { passive: false });

    document.addEventListener("mousedown", (e) => {
        if (e.button !== 0) return;
        const btn = getMicBtn(e.target);
        if (!btn) return;
        micMousePressStartTime = Date.now();
        if (isRecording) {
            window.isVoiceMicLocked = false;
            window.stopVoiceRecording();
        } else {
            window.startVoiceRecording();
        }
    });

    document.addEventListener("mouseup", (e) => {
        if (e.button !== 0) return;
        const btn = getMicBtn(e.target);
        if (!btn && micMousePressStartTime === 0) return;
        const duration = Date.now() - micMousePressStartTime;
        micMousePressStartTime = 0;
        if (duration >= 400 && isRecording && !window.isVoiceMicLocked) {
            window.stopVoiceRecording();
        } else if (duration < 400 && isRecording) {
            window.isVoiceMicLocked = true;
            updateMicButtonsUI(true);
        }
    });
}
initMicButtonEvents();

window.startVoiceRecording = async function () {
    if (isRecording) return;
    isRecording = true;

    if (navigator.audioSession) {
        try { navigator.audioSession.type = "play-and-record"; } catch (e) {}
    }

    ensureAudioContext();
    if (audioCtx && audioCtx.state === "suspended") {
        try { await audioCtx.resume(); } catch (e) {}
    }
    ensureMobileAudioClock();

    // ลดความดังเสียงบรรยากาศชั่วคราวขณะกดไมค์พูด
    if (typeof ambientGain !== "undefined" && ambientGain && audioCtx) {
        try { ambientGain.gain.setTargetAtTime(0.05, audioCtx.currentTime, 0.05); } catch (e) {}
    }

    playSFXPanned("radio.ogg", 0, 0.85);
    updateMicButtonsUI(true);

    try {
        let stream = null;
        if (window.cachedMicStream && window.cachedMicStream.active && window.cachedMicStream.getAudioTracks().some(t => t.readyState === "live")) {
            stream = window.cachedMicStream;
        } else {
            if (window.cachedMicStream) {
                try { window.cachedMicStream.getTracks().forEach(t => t.stop()); } catch (e) {}
                window.cachedMicStream = null;
            }
            const isMobileDevice = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent);
            const constraints = isMobileDevice
                ? { audio: { echoCancellation: true, noiseSuppression: false, autoGainControl: false } }
                : { audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } };
            try {
                stream = await navigator.mediaDevices.getUserMedia(constraints);
            } catch (mErr) {
                stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            }
            window.cachedMicStream = stream;
        }
        liveMicStream = stream;

        if (!isRecording) return;

        if (socket && socket.connected && audioCtx) {
            liveStreamId = "web_" + Date.now() + "_" + Math.floor(Math.random() * 10000);
            const vcChannel = window.currentVoiceChannel || "team";
            const myName = getCurrentUsername();
            socket.emit("voice_stream_start", {
                room_id: currentRoomId,
                stream_id: liveStreamId,
                channel: vcChannel,
                x: playerState.x,
                y: playerState.y,
                username: myName
            });
            activeVoiceSpeakers.set(liveStreamId, { sender: myName + " (คุณ)", channel: vcChannel, lastTs: Date.now() });
            renderVoiceSpeakingIndicator();

            liveMicSource = audioCtx.createMediaStreamSource(stream);
            window._liveMicSource = liveMicSource;
            const emitVoiceChunk = (int16Array) => {
                const rawBuffer = int16Array.buffer.slice(int16Array.byteOffset, int16Array.byteOffset + int16Array.byteLength);
                const curCh = window.currentVoiceChannel || "team";
                if (liveStreamId && activeVoiceSpeakers.has(liveStreamId)) {
                    const sRec = activeVoiceSpeakers.get(liveStreamId);
                    sRec.channel = curCh;
                    sRec.lastTs = Date.now();
                }
                if (window.isVoiceLoopbackTest) {
                    WebVoiceStreamReceiver.handleChunk({
                        stream_id: "self_loopback_" + (liveStreamId || "test"),
                        channel: "team",
                        team: playerState.team,
                        chunk: rawBuffer,
                        sender: myName,
                        is_loopback: true
                    });
                }
                if (socket && socket.connected) {
                    socket.emit("voice_stream_chunk", {
                        room_id: currentRoomId,
                        stream_id: liveStreamId,
                        channel: curCh,
                        chunk: rawBuffer,
                        x: playerState.x,
                        y: playerState.y,
                        username: myName
                    });
                }
            };

            liveMicMuteGain = audioCtx.createGain();
            liveMicMuteGain.gain.setValueAtTime(0.00001, audioCtx.currentTime);
            liveMicMuteGain.connect(audioCtx.destination);

            let workletSupported = await ensureVoiceWorklet();
            if (workletSupported && isRecording) {
                liveMicWorkletNode = new AudioWorkletNode(audioCtx, "voice-stream-processor");
                window._liveMicWorkletNode = liveMicWorkletNode;
                liveMicWorkletNode.port.onmessage = (ev) => {
                    if (!isRecording) return;
                    let int16 = new Int16Array(ev.data);
                    emitVoiceChunk(int16);
                };
                liveMicSource.connect(liveMicWorkletNode);
                liveMicWorkletNode.connect(liveMicMuteGain);
            } else if (isRecording) {
                const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent);
                const bufSize = isMobile ? 4096 : 2048;
                liveMicProcessor = audioCtx.createScriptProcessor(bufSize, 1, 1);
                window._liveMicProcessor = liveMicProcessor;
                liveMicSource.connect(liveMicProcessor);
                liveMicProcessor.connect(liveMicMuteGain);

                let spBuffer = new Int16Array(2400);
                let spBufferIndex = 0;
                let inRate = audioCtx.sampleRate || 48000;
                let ratio = inRate / 24000.0;
                let phase = 0.0;
                let lastInSample = 0.0;

                liveMicProcessor.onaudioprocess = function (ev) {
                    if (!isRecording) return;
                    let inputData = ev.inputBuffer.getChannelData(0);
                    let inLen = inputData.length;
                    let pos = phase;
                    while (pos < inLen) {
                        let idx = Math.floor(pos);
                        let frac = pos - idx;
                        let s0 = idx < inLen ? inputData[idx] : lastInSample;
                        let s1 = idx + 1 < inLen ? inputData[idx + 1] : s0;
                        let interpolated = s0 + frac * (s1 - s0);
                        let s = interpolated * 2.0;
                        if (s > 0.85) s = 0.85 + (s - 0.85) * 0.25;
                        else if (s < -0.85) s = -0.85 + (s + 0.85) * 0.25;
                        s = Math.max(-0.99, Math.min(0.99, s));
                        spBuffer[spBufferIndex++] = s < 0 ? s * 0x8000 : s * 0x7FFF;
                        if (spBufferIndex >= 2400) {
                            emitVoiceChunk(spBuffer.slice(0, 2400));
                            spBufferIndex = 0;
                        }
                        pos += ratio;
                    }
                    phase = pos - inLen;
                    lastInSample = inputData[inLen - 1];
                };
            }
        }
    } catch (err) {
        console.error("Voice stream error:", err);
        isRecording = false;
        window.isVoiceMicLocked = false;
        if (typeof ambientGain !== "undefined" && ambientGain && audioCtx) {
            try { ambientGain.gain.setTargetAtTime(0.18, audioCtx.currentTime, 0.08); } catch (e) {}
        }
        updateMicButtonsUI(false);
        announceToPlayer("ไม่สามารถใช้งานไมโครโฟนได้ กรุณาอนุญาตสิทธิ์ไมโครโฟนในเบราว์เซอร์ (และต้องเปิดผ่าน HTTPS)");
    }
};

window.stopVoiceRecording = function () {
    if (!isRecording) return;
    isRecording = false;
    window.isVoiceMicLocked = false;

    if (typeof ambientGain !== "undefined" && ambientGain && audioCtx) {
        try {
            const muffled = (typeof isUnconsciousMuffled !== "undefined" && isUnconsciousMuffled);
            ambientGain.gain.setTargetAtTime(muffled ? 0.14 : 0.18, audioCtx.currentTime, 0.08);
        } catch (e) {}
    }

    playSFXPanned("radio.ogg", 0, 0.85);
    updateMicButtonsUI(false);

    if (liveMicWorkletNode) {
        try {
            liveMicWorkletNode.port.onmessage = null;
            liveMicWorkletNode.disconnect();
        } catch (e) {}
        liveMicWorkletNode = null;
        window._liveMicWorkletNode = null;
    }
    if (liveMicProcessor) {
        try {
            liveMicProcessor.disconnect();
            liveMicProcessor.onaudioprocess = null;
        } catch (e) {}
        liveMicProcessor = null;
        window._liveMicProcessor = null;
    }
    if (liveMicMuteGain) {
        try { liveMicMuteGain.disconnect(); } catch (e) {}
        liveMicMuteGain = null;
    }
    if (liveMicSource) {
        try { liveMicSource.disconnect(); } catch (e) {}
        liveMicSource = null;
        window._liveMicSource = null;
    }
    if (liveStreamId) {
        activeVoiceSpeakers.delete(liveStreamId);
        renderVoiceSpeakingIndicator();
        try {
            if (window.isVoiceLoopbackTest) {
                WebVoiceStreamReceiver.handleStop({ stream_id: "self_loopback_" + liveStreamId });
            }
            if (socket && socket.connected) {
                socket.emit("voice_stream_stop", {
                    room_id: currentRoomId,
                    stream_id: liveStreamId,
                    channel: window.currentVoiceChannel || "team",
                    username: getCurrentUsername()
                });
            }
        } catch (e) {}
        liveStreamId = null;
    }
    liveMicStream = null;
};

const WebVoiceStreamReceiver = {
    sessions: {},
    calcSpatial: function (channel, senderTeam, senderX, senderY) {
        if (channel === "team") {
            if (senderTeam && senderTeam !== playerState.team) {
                return { pan: 0, vol: 0 };
            }
            return { pan: 0, vol: 1.0 };
        }
        if (channel === "global") {
            return { pan: 0, vol: 1.0 };
        }
        const sp = calculateSpatialPanVol(
            senderX !== undefined ? parseFloat(senderX) : playerState.x,
            senderY !== undefined ? parseFloat(senderY) : playerState.y,
            playerState.x,
            playerState.y,
            playerState.angle,
            24.0
        );
        return { pan: sp.pan, vol: sp.vol };
    },
    handleStart: function (data) {
        if (!data || !data.stream_id) return;
        if (!data.is_loopback && data.sender_sid && socket && data.sender_sid === socket.id) return;
        const ch = data.channel || "team";
        if (!data.is_loopback && ch === "team" && data.team && data.team !== playerState.team) return;
        activeVoiceSpeakers.set(data.stream_id, {
            sender: data.sender || "ทหาร",
            channel: ch,
            lastTs: Date.now()
        });
        renderVoiceSpeakingIndicator();
        playSFXPanned("radio.ogg", 0, 0.55);
    },
    handleChunk: function (data) {
        if (!data || !data.stream_id || !data.chunk) return;
        if (!data.is_loopback && data.sender_sid && socket && data.sender_sid === socket.id) return;
        const ch = data.channel || "team";
        if (!data.is_loopback && ch === "team" && data.team && data.team !== playerState.team) return;

        if (!data.is_loopback) {
            activeVoiceSpeakers.set(data.stream_id, {
                sender: data.sender || "ทหาร",
                channel: ch,
                lastTs: Date.now()
            });
            renderVoiceSpeakingIndicator();
        }

        ensureAudioContext();
        if (!audioCtx) return;
        if (audioCtx.state === "suspended") {
            audioCtx.resume().catch(() => {});
        }

        let session = this.sessions[data.stream_id];
        if (!session) {
            const gain = audioCtx.createGain();
            const panner = audioCtx.createStereoPanner ? audioCtx.createStereoPanner() : null;
            if (panner) {
                gain.connect(panner);
                panner.connect(audioCtx.destination);
            } else {
                gain.connect(audioCtx.destination);
            }
            session = {
                gain: gain,
                panner: panner,
                x: data.x || 0,
                y: data.y || 0,
                team: data.team || "alpha",
                channel: ch,
                nextPlayTime: 0,
                started: false
            };
            this.sessions[data.stream_id] = session;
        }

        if (data.x !== undefined) session.x = data.x;
        if (data.y !== undefined) session.y = data.y;
        if (data.team !== undefined) session.team = data.team;

        const spatial = this.calcSpatial(ch, session.team, session.x, session.y);
        if (spatial.vol <= 0) return;

        const now = audioCtx.currentTime;
        if (session.panner) {
            session.panner.pan.setValueAtTime(spatial.pan, now);
        }
        session.gain.gain.setValueAtTime(spatial.vol, now);

        let f32 = null;
        try {
            if (
                data.chunk instanceof ArrayBuffer ||
                (typeof Uint8Array !== "undefined" && data.chunk instanceof Uint8Array) ||
                (typeof ArrayBuffer !== "undefined" && ArrayBuffer.isView && ArrayBuffer.isView(data.chunk))
            ) {
                const buffer = data.chunk.buffer || data.chunk;
                const byteOffset = data.chunk.byteOffset || 0;
                const byteLength = data.chunk.byteLength || buffer.byteLength;
                const int16 = new Int16Array(buffer, byteOffset, Math.floor(byteLength / 2));
                const len = int16.length;
                f32 = new Float32Array(len);
                for (let i = 0; i < len; i++) {
                    f32[i] = int16[i] / 32768.0;
                }
            } else if (typeof data.chunk === "string") {
                const bin = atob(data.chunk);
                const len = Math.floor(bin.length / 2);
                f32 = new Float32Array(len);
                for (let i = 0; i < len; i++) {
                    let low = bin.charCodeAt(i * 2);
                    let high = bin.charCodeAt(i * 2 + 1);
                    let v = (high << 8) | low;
                    if (v >= 0x8000) v -= 0x10000;
                    f32[i] = v / 32768.0;
                }
            }
        } catch (e) {
            return;
        }

        if (!f32 || f32.length === 0) return;

        const chunkRate = 24000;
        const buffer = audioCtx.createBuffer(1, f32.length, chunkRate);
        buffer.copyToChannel(f32, 0);

        const src = audioCtx.createBufferSource();
        src.buffer = buffer;
        src.connect(session.gain);

        const targetDelay = 0.20;
        if (!session.started || now - session.nextPlayTime > 0.40) {
            session.nextPlayTime = now + targetDelay;
            session.started = true;
        } else if (session.nextPlayTime < now) {
            session.nextPlayTime = now;
        }

        const queueLag = session.nextPlayTime - now;
        const rateAdj = Math.max(-0.025, Math.min(0.025, (queueLag - targetDelay) * 0.15));
        src.playbackRate.value = 1.0 + rateAdj;
        src.start(session.nextPlayTime);
        session.nextPlayTime += buffer.duration / src.playbackRate.value;
        src.onended = function () {
            try { src.disconnect(); } catch (e) {}
        };
    },
    handleStop: function (data) {
        if (!data || !data.stream_id) return;
        activeVoiceSpeakers.delete(data.stream_id);
        renderVoiceSpeakingIndicator();
        const s = this.sessions[data.stream_id];
        if (s) {
            setTimeout(() => {
                delete this.sessions[data.stream_id];
            }, 600);
        }
    }
};

socket.on("voice_stream_start", (d) => {
    if (!d || (d.room_id && d.room_id !== currentRoomId)) return;
    try { WebVoiceStreamReceiver.handleStart(d); } catch (e) {}
});
socket.on("voice_stream_chunk", (d) => {
    if (!d || (d.room_id && d.room_id !== currentRoomId)) return;
    try { WebVoiceStreamReceiver.handleChunk(d); } catch (e) {}
});
socket.on("voice_stream_stop", (d) => {
    if (!d || (d.room_id && d.room_id !== currentRoomId)) return;
    try { WebVoiceStreamReceiver.handleStop(d); } catch (e) {}
});

// ==========================================
// ⌨ KEYBOARD CONTROLS (ตรงตามสเปกทุกปุ่ม)
// ==========================================
function turnPlayer(action) {
    if (playerState && playerState.is_spectator) {
        spectatorTurnView(action);
        return;
    }
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    if (!playerState || playerState.is_spectator) return;
    if (!playerState.alive || (playerState.hp || 0) <= 0) {
        const now = Date.now();
        if (now - lastWallHitTime > 500) {
            lastWallHitTime = now;
            playSFXPanned("error_beep.ogg", 0, 0.8);
            announceToPlayer("คุณหมดสติอยู่ ขยับไม่ได้! รอเพื่อนร่วมทีมมากด Enter ชุบชีวิต");
        }
        return;
    }

    let announceMsg = "";
    if (action === "turn_left") {
        playerState.angle = ((playerState.angle - 90) % 360 + 360) % 360;
        announceMsg = `หันซ้าย มุ่งหน้า${getDirectionName(playerState.angle)}`;
    } else if (action === "turn_right") {
        playerState.angle = ((playerState.angle + 90) % 360 + 360) % 360;
        announceMsg = `หันขวา มุ่งหน้า${getDirectionName(playerState.angle)}`;
    } else if (action === "face_north") {
        playerState.angle = 0;
        announceMsg = "ปรับทิศทางหันหน้าตรงไปทางทิศเหนือ";
    } else if (action === "turn_back") {
        playerState.angle = ((playerState.angle + 180) % 360 + 360) % 360;
        announceMsg = `กลับหลังหัน มุ่งหน้า${getDirectionName(playerState.angle)}`;
    } else {
        return;
    }

    playSFXPanned("weedscuff.ogg", 0, 0.85);
    announceToPlayer(announceMsg);
    syncDownedBeeSwarms();
    updateHUD();
    drawRadarCanvas();
    if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.updatePlayerAngle === "function") {
        window.Tactical3DRenderer.updatePlayerAngle(playerState.angle);
    }
    socket.emit("player_move", {
        action,
        room_id: currentRoomId,
        username: getCurrentUsername(),
        x: playerState.x,
        y: playerState.y,
        angle: playerState.angle
    });
}
window.turnPlayer = turnPlayer;

function selectWeaponSlot(slotKey) {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    const cleanSlot = String(slotKey || "1");
    if (!["1", "2", "3", "4", "5", "6"].includes(cleanSlot)) return;
    socket.emit("select_slot", {
        slot: cleanSlot,
        room_id: currentRoomId,
        username: getCurrentUsername()
    });
}
window.selectWeaponSlot = selectWeaponSlot;

function dropWeaponSlot(slotKey = null) {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    const targetSlot = slotKey !== null && slotKey !== undefined ? String(slotKey) : String(playerState.current_slot || "1");
    if (!["1", "2", "3", "4", "5", "6"].includes(targetSlot)) return;
    const slotObj = playerState.slots ? playerState.slots[targetSlot] : null;
    if (slotObj && slotObj.empty) {
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer(`สล็อต ${targetSlot} ว่างเปล่าอยู่แล้ว ไม่มีอาวุธให้ทิ้ง`);
        return;
    }
    socket.emit("drop_weapon", {
        slot: targetSlot,
        room_id: currentRoomId,
        username: getCurrentUsername()
    });
}
window.dropWeaponSlot = dropWeaponSlot;

function triggerReloadWeapon() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    socket.emit("reload_weapon", {
        room_id: currentRoomId,
        username: getCurrentUsername()
    });
}
window.triggerReloadWeapon = triggerReloadWeapon;

window.addEventListener("keydown", (e) => {
    ensureAudioContext();

    // หากหน้าต่างตั้งค่าเริ่มต้นครั้งแรก (#first-time-setup-modal) กำลังเปิดอยู่ ให้หยุดการควบคุมเกมทั้งหมด
    if (isFirstTimeSetupOpen()) {
        if (typeof handleFirstTimeSetupKeydown === "function") {
            handleFirstTimeSetupKeydown(e);
        }
        return;
    }

    // หากหน้าต่างแสดงความยินดี (Victory Modal) กำลังเปิดอยู่ ให้กด Enter / 1 เพื่อเริ่มใหม่ หรือกด 2 / Esc เพื่อจัดการทีม
    const vModal = document.getElementById("victory-modal");
    if (vModal && vModal.style.display !== "none") {
        const k = e.key;
        const c = e.code;
        if (k === "Enter" || c === "Enter" || c === "NumpadEnter" || k === "1" || c === "Digit1" || c === "Numpad1") {
            e.preventDefault();
            playAgainNewRound();
            return;
        }
        if (k === "2" || c === "Digit2" || c === "Numpad2") {
            e.preventDefault();
            goBackToTeamLobby();
            return;
        }
        if (k === "3" || c === "Digit3" || c === "Numpad3" || k === "Escape" || c === "Escape") {
            e.preventDefault();
            goBackToMainLobby();
            return;
        }
        if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space", "KeyQ", "KeyE", "KeyW", "KeyR", "KeyF", "KeyM", "Delete", "KeyI", "KeyP", "KeyV", "KeyD"].includes(c) || [" ", "4", "5", "6"].includes(k)) {
            e.preventDefault();
            notifyRoundLockout();
            return;
        }
    }

    // หากกำลังพิมพ์ในช่องพิมพ์ข้อความ (#chat-input)
    if (e.target && e.target.id === "chat-input") {
        if (e.key === "Enter") {
            e.preventDefault();
            submitChatForm();
            return;
        }
        if (e.key === "Escape") {
            e.preventDefault();
            closeChatForm(false);
            return;
        }
        if (e.code === "Backslash" || e.key === "\\" || e.keyCode === 220) {
            e.preventDefault();
            cycleSendChannel();
            return;
        }
        return;
    }

    // หากกำลังเปิดเมนูคลังแสง/รายชื่อเพื่อน
    if (currentMode === "menu") {
        handleMenuKeydown(e);
        return;
    }

    // Ignore if typing in any other input box (ยกเว้นช่องรับคีย์บอร์ดบลูทูธ #blind-bt-kbd-input และ #sighted-bt-kbd-input!)
    const isBtKbdCapture = Boolean(e.target && (e.target.id === "blind-bt-kbd-input" || e.target.id === "sighted-bt-kbd-input"));
    if (e.target && !isBtKbdCapture && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) {
        return;
    }
    // ในโหมดคนตาดีบนมือถือ หากก่อนหน้านี้แตะปุ่มบนจอค้างโฟกัสไว้ ให้คลายโฟกัสก่อน เพื่อไม่ให้กด Space/Enter บนคีย์บอร์ดไปซ้ำกับปุ่มบนจอ
    if (currentUIMode === "sighted_mobile" && e.target && e.target.tagName === "BUTTON") {
        try { e.target.blur(); } catch (err) {}
    }

    const key = e.key || "";
    const code = e.code || "";
    const kc = e.keyCode || e.which || 0;

    // ปล่อยผ่านถ้าเป็น Android IME composition 229 เพื่อให้ event 'input' บน #blind-bt-kbd-input จับตัวอักษรแทน
    if (isBtKbdCapture && (kc === 229 || key === "Unidentified" || key === "Process")) {
        return;
    }
    if (isBtKbdCapture) {
        lastBtKeydownHandledTs = Date.now();
    }

    // Shift + S: เปิด/ปิดเสียงพูดอ่านในตัว (Built-in Thai TTS) สำหรับโทรศัพท์ที่ Screen Reader ไม่อ่าน
    if (e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey && (code === "KeyS" || key === "S" || key === "s" || key === "ฆ")) {
        e.preventDefault();
        toggleBlindBuiltInTTS();
        return;
    }

    // 1. สลับช่องส่งข้อความ: โลก, พื้นที่, ทีม (ปุ่ม \)
    const isBackslash = code === "Backslash" || key === "\\" || key === "ฃ" || key === "ฅ" || e.keyCode === 220;
    if (isBackslash) {
        e.preventDefault();
        cycleSendChannel();
        return;
    }

    // 2. ปรับเปลี่ยนตัวกรองข้อความ: ทั้งหมด, โลก, พื้นที่, ทีม, ระบบ (ปุ่ม [ บ / ] ล)
    const isBracketLeft = code === "BracketLeft" || key === "[" || key === "บ" || e.keyCode === 219;
    if (isBracketLeft) {
        e.preventDefault();
        cycleChatFilter(-1);
        return;
    }

    const isBracketRight = code === "BracketRight" || key === "]" || key === "ล" || e.keyCode === 221;
    if (isBracketRight) {
        e.preventDefault();
        cycleChatFilter(1);
        return;
    }

    // 3. ระบบอ่านข้อความย้อนหลัง / ถัดไป ตามตัวกรองที่เลือกไว้ (ปุ่ม , . < >)
    const isComma = key === "," || key === "<" || code === "Comma" || key === "ม" || key === "ฒ" || e.keyCode === 188;
    if (isComma) {
        e.preventDefault();
        navigateFilteredChat(-1, e.shiftKey || key === "<" || key === "ฒ");
        return;
    }

    const isPeriod = key === "." || key === ">" || code === "Period" || key === "ใ" || key === "ฬ" || e.keyCode === 190;
    if (isPeriod) {
        e.preventDefault();
        navigateFilteredChat(1, e.shiftKey || key === ">" || key === "ฬ");
        return;
    }

    if (isBrowsingChatHistory && ![",", ".", "<", ">", "Comma", "Period"].includes(code)) {
        isBrowsingChatHistory = false;
        chatFilterIndex = -1;
    }

    // Hotkey G: เริ่มการรบ 4v4 ทันทีสำหรับเจ้าของห้องในสถานะ waiting
    if ((key === "g" || key === "G" || key === "เ" || code === "KeyG") && currentRoomStatus === "waiting") {
        e.preventDefault();
        if (isRoomCreator) {
            hostStartMatchNow();
        } else {
            announceToPlayer(`เฉพาะเจ้าของห้อง (${currentRoomCreator}) เท่านั้นที่สามารถกดเริ่มการรบได้`);
        }
        return;
    }

    // คีย์ลัด Alt+Shift+P: สร้างห้องศึกบอท 4v4 สู้กันเองแล้วสลับเข้าโหมดผู้ชมทันที (ทดสอบระบบผู้ชมเหมือนดูหนัง)
    if (e.altKey && e.shiftKey && !e.ctrlKey && !e.metaKey && (code === "KeyP" || key === "p" || key === "P" || key === "ย" || key === "ญ" || (e.keyCode || e.which || 0) === 80)) {
        e.preventDefault();
        startBotExhibitionSpectatorDemo();
        return;
    }

    // โหมดรับชมการต่อสู้ (Esports Spectator Mode):
    // - Enter: เปิดเมนูผู้ชม (เลือกจ้องตัวละคร / แพนอิสระ / วาร์ปไปจุดปะทะ / สลับมุมกล้อง / ออกจากห้อง)
    // - ลูกศร (หรือ WASD): แพนกล้อง/จุดรับเสียงอิสระไร้เสียงเดินและทะลุกำแพงได้!
    // - Q / E: หันกล้องซ้าย-ขวา | Tab: สลับมุมกล้อง TPS/FPS/โดรน | Space: วาร์ปไปจุดปะทะล่าสุด
    // - เลข 1-4: จ้องฝั่งทหาร | เลข 5-8: จ้องฝั่งผู้ก่อการร้าย | เลข 0: ปลดเป็นแพนกล้องอิสระ | C: เช็กตำแหน่ง+คะแนน
    if (playerState && playerState.is_spectator) {
        if (code === "Enter" || key === "Enter" || code === "NumpadEnter") {
            e.preventDefault();
            openSpectatorMenu();
            return;
        }
        if (code === "ArrowUp" || key === "ArrowUp" || code === "KeyW") {
            e.preventDefault();
            spectatorPanMove("forward");
            return;
        }
        if (code === "ArrowDown" || key === "ArrowDown" || code === "KeyS") {
            e.preventDefault();
            spectatorPanMove("backward");
            return;
        }
        if (code === "ArrowLeft" || key === "ArrowLeft" || code === "KeyA") {
            e.preventDefault();
            spectatorPanMove("strafe_left");
            return;
        }
        if (code === "ArrowRight" || key === "ArrowRight" || code === "KeyD") {
            e.preventDefault();
            spectatorPanMove("strafe_right");
            return;
        }
        if (code === "KeyQ" || key === "q" || key === "Q" || key === "ๆ") {
            e.preventDefault();
            spectatorTurnView("turn_left");
            return;
        }
        if (code === "KeyE" || key === "e" || key === "E" || key === "ำ") {
            e.preventDefault();
            spectatorTurnView("turn_right");
            return;
        }
        if (code === "Space" || key === " ") {
            e.preventDefault();
            spectatorJumpToLastAction();
            return;
        }
        if (code === "Tab" || key === "Tab") {
            e.preventDefault();
            spectatorCycleCameraView();
            return;
        }
        if (code === "KeyC" || key === "c" || key === "C" || key === "แ") {
            e.preventDefault();
            announceSpectatorLocationAndScore();
            return;
        }
        if (code === "KeyM" || key === "m" || key === "M" || key === "ท") {
            e.preventDefault();
            casterVoiceSystem.toggleMute();
            return;
        }
        if (code === "KeyT" || code === "KeyH" || key === "t" || key === "T" || key === "h" || key === "H") {
            e.preventDefault();
            announceSpectatorStatus();
            return;
        }
        const specThaiDigits = { "ๅ": "1", "/": "2", "-": "3", "ภ": "4", "ถ": "5", "ุ": "6", "ึ": "7", "ค": "8", "จ": "0" };
        let specDigit = "";
        if (/^Digit([0-8])$/.test(code)) specDigit = code.slice(5);
        else if (/^Numpad([0-8])$/.test(code)) specDigit = code.slice(6);
        else if (/^[0-8]$/.test(key)) specDigit = key;
        else if (specThaiDigits[key]) specDigit = specThaiDigits[key];
        if (specDigit !== "") {
            e.preventDefault();
            if (specDigit === "0") {
                spectatorSetFreeMode(true);
            } else {
                spectatorFollowSlot(parseInt(specDigit, 10));
            }
            return;
        }
        if (["KeyR", "KeyF", "KeyG", "KeyM", "KeyB", "KeyI", "KeyP", "KeyV"].includes(code)) {
            e.preventDefault();
            return;
        }
    }

    // หากอยู่ในช่วงพักรอบ 60 วินาที หรือจบแมตช์ 5/5 รอบ ให้ล็อกการควบคุมการรบและการเคลื่อนที่ทั้งหมด
    if (isAnyRoundLocked()) {
        const isChatOpenKey = (key === "/" || key === "ฝ" || (code === "Slash" && !e.shiftKey));
        if (isChatOpenKey) {
            e.preventDefault();
            openChatForm();
            return;
        }
        const blockedCodes = [
            "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight",
            "KeyQ", "KeyE", "KeyW", "Space", "KeyR", "Delete", "NumpadDecimal",
            "KeyF", "KeyM", "KeyI", "KeyP", "KeyV", "KeyD", "KeyB", "Enter", "NumpadEnter",
            "Digit1", "Digit2", "Digit3", "Digit4", "Digit5", "Digit6",
            "Numpad1", "Numpad2", "Numpad3", "Numpad4", "Numpad5", "Numpad6"
        ];
        const blockedKeys = [
            "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight",
            " ", "1", "2", "3", "4", "5", "6",
            "r", "R", "พ", "ฑ", "Delete", "Del",
            "f", "F", "ด", "m", "M", "ภ", "Enter"
        ];
        if (blockedCodes.includes(code) || blockedKeys.includes(key) || e.keyCode === 46) {
            e.preventDefault();
            notifyRoundLockout();
            return;
        }
    }

    // 1. ลูกศรซ้าย-ขวา-หน้า-หลัง เดินทีละก้าว (รองรับทั้ง PC และคีย์บอร์ดบลูทูธ iOS/Android)
    if (key === "ArrowUp" || key === "Up" || code === "ArrowUp" || kc === 38) {
        e.preventDefault();
        stepMove("forward");
        return;
    }
    if (key === "ArrowDown" || key === "Down" || code === "ArrowDown" || kc === 40) {
        e.preventDefault();
        stepMove("backward");
        return;
    }
    if (key === "ArrowLeft" || key === "Left" || code === "ArrowLeft" || kc === 37) {
        e.preventDefault();
        stepMove("strafe_left");
        return;
    }
    if (key === "ArrowRight" || key === "Right" || code === "ArrowRight" || kc === 39) {
        e.preventDefault();
        stepMove("strafe_right");
        return;
    }

    // หมุนทิศทาง Q / E / W (รองรับทั้งแป้น EN, TH และคีย์บอร์ดบลูทูธที่ไม่มี e.code)
    if (code === "KeyQ" || key === "q" || key === "Q" || key === "ๆ" || key === "๐" || kc === 81) {
        e.preventDefault();
        turnPlayer("turn_left");
        return;
    }
    if (code === "KeyE" || key === "e" || key === "E" || key === "ำ" || key === "ฎ" || kc === 69) {
        e.preventDefault();
        turnPlayer("turn_right");
        return;
    }
    if (code === "KeyW" || key === "w" || key === "W" || key === "ไ" || key === "\"" || kc === 87) {
        e.preventDefault();
        turnPlayer("face_north");
        return;
    }

    // 2. เลข 1 2 3 4 5 6 เป็นสล็อตอาวุธ (รองรับ Digit1-6, Numpad1-6 และแถวตัวเลขแป้นไทย)
    const slotDigitMap = {
        "1": "1", "Digit1": "1", "Numpad1": "1", "ๅ": "1",
        "2": "2", "Digit2": "2", "Numpad2": "2",
        "3": "3", "Digit3": "3", "Numpad3": "3", "-": "3",
        "4": "4", "Digit4": "4", "Numpad4": "4", "ภ": "4",
        "5": "5", "Digit5": "5", "Numpad5": "5", "ถ": "5",
        "6": "6", "Digit6": "6", "Numpad6": "6", "ุ": "6"
    };
    const resolvedSlot = slotDigitMap[code] || slotDigitMap[key] || (kc >= 49 && kc <= 54 ? String(kc - 48) : null);
    if (resolvedSlot) {
        e.preventDefault();
        selectWeaponSlot(resolvedSlot);
        return;
    }

    // 3. Space ใช้อาวุธ (รองรับทั้งกดทีละนัด และกดค้างสำหรับปืนกล Auto)
    if (code === "Space" || key === " " || key === "Spacebar" || kc === 32) {
        e.preventDefault();
        if (!e.repeat) {
            spaceHeld = true;
            triggerFire(false);
            startAutoFireLoop();
        }
        return;
    }

    // 4. R ใส่ลูกกระสุนสำหรับอาวุธที่ต้องใส่ลูกกระสุน
    if (code === "KeyR" || key === "r" || key === "R" || key === "พ" || key === "ฑ" || kc === 82) {
        e.preventDefault();
        triggerReloadWeapon();
        return;
    }

    // 5. A เช็คแม็กกาซีน
    if (code === "KeyA" || key === "a" || key === "A" || key === "ฟ" || key === "ฤ" || kc === 65) {
        e.preventDefault();
        checkMagazine();
        return;
    }

    // 6. Z เช็คจำนวนกระสุนที่อยู่ในรังเพลิงปืน
    if (code === "KeyZ" || key === "z" || key === "Z" || key === "ผ" || key === "(" || kc === 90) {
        e.preventDefault();
        checkChamber();
        return;
    }

    // 7. C เช็คพิกัด (ตามคำสั่งล่าสุดของผู้ใช้)
    if (code === "KeyC" || key === "c" || key === "C" || key === "แ" || key === "ฉ" || kc === 67) {
        e.preventDefault();
        checkCoordinates();
        return;
    }

    // 8. H เช็คเลือด HP (ตามคำสั่งล่าสุดของผู้ใช้)
    if (code === "KeyH" || key === "h" || key === "H" || key === "้" || key === "็" || kc === 72) {
        e.preventDefault();
        checkHP();
        return;
    }

    // 9. L เช็คเลเวล (Level) และค่าประสบการณ์ (EXP) ในการขึ้นเลเวลถัดไป
    if (code === "KeyL" || key === "l" || key === "L" || key === "ส" || key === "ศ" || kc === 76) {
        e.preventDefault();
        checkLevelAndExp();
        return;
    }

    // 10. Delete ทิ้งอาวุธในสล็อตที่โฟกัสอยู่ลงบนพื้น
    if (key === "Delete" || code === "Delete" || key === "Del" || code === "NumpadDecimal" || kc === 46) {
        e.preventDefault();
        dropWeaponSlot();
        return;
    }

    // 11. F เก็บอาวุธปืน/แม็กกาซีนที่ตกอยู่บนพื้น (ส่งคำสั่ง pickup_item ตรงไปยังเซิร์ฟเวอร์เสมอ)
    if (code === "KeyF" || key === "f" || key === "F" || key === "ด" || key === "โ" || kc === 70) {
        e.preventDefault();
        pickupGroundItem();
        return;
    }

    // 11.5 G (กดค้างเพื่อพูด Voice Chat | Alt+G เปิด/ปิดไมค์ค้าง | Shift+G สลับช่องพูด | Ctrl+Shift+G ทดสอบไมค์)
    if (code === "KeyG" || key === "g" || key === "G" || key === "เ" || key === "ฌ" || kc === 71) {
        e.preventDefault();
        if ((e.ctrlKey || e.metaKey) && e.shiftKey) {
            window.toggleVoiceLoopbackTest();
            return;
        }
        if (!e.ctrlKey && !e.metaKey && !e.altKey && e.shiftKey) {
            window.cycleVoiceChannel();
            return;
        }
        if (!e.ctrlKey && !e.metaKey && !e.shiftKey && e.altKey) {
            if (e.repeat) return;
            window.toggleVoiceMicLock();
            return;
        }
        if (!e.shiftKey && !e.altKey && !e.ctrlKey && !e.metaKey) {
            if (e.repeat) return;
            window.startVoiceRecording();
        }
        return;
    }

    // 12. B ระหว่างรบจริงเปิดเมนูคำสั่งด่วนยุทธวิธี (6 คำสั่ง); ในห้องรอเปิดเมนูจัดการทีม/บอท 4v4
    if (code === "KeyB" || key === "b" || key === "B" || key === "ิ" || key === "ฺ" || kc === 66) {
        e.preventDefault();
        handleKeyBAction();
        return;
    }

    // 13. ระบบแทรคเป้าหมายด้วยเสียง 3 มิติ (Tracking System):
    // I = สแกนและแทรคไอเทมที่ตกอยู่บนพื้นรอบตัว
    if (code === "KeyI" || key === "i" || key === "I" || key === "ร" || key === "ณ" || kc === 73) {
        e.preventDefault();
        openTrackItemsMenu();
        return;
    }

    // P = สแกนและแทรคคน (เพื่อนร่วมทีม / ข้าศึก / บอท) รอบตัว
    if (code === "KeyP" || key === "p" || key === "P" || key === "ย" || key === "ญ" || kc === 80) {
        e.preventDefault();
        openTrackPlayersMenu();
        return;
    }

    // V = สแกนและแทรคสถานที่สำคัญบนแผนที่เกาะ 100x100
    if (code === "KeyV" || key === "v" || key === "V" || key === "อ" || key === "ฮ" || kc === 86) {
        e.preventDefault();
        openTrackLocationsMenu();
        return;
    }

    // D = เช็คระยะทางและทิศทางสัมพัทธ์ของเป้าหมายที่แทรคอยู่ (เช่น อยู่ด้านซ้าย 3 ก้าว และข้างหน้า 1 ก้าว)
    if (code === "KeyD" || key === "d" || key === "D" || key === "ก" || key === "ฏ" || kc === 68) {
        e.preventDefault();
        checkTrackedDistance();
        return;
    }

    // O = เช็ครายชื่อเพื่อนทหารที่ออนไลน์และระยะห่าง
    if (code === "KeyO" || key === "o" || key === "O" || key === "น" || key === "ฯ" || kc === 79) {
        e.preventDefault();
        openOnlinePlayersMenu();
        return;
    }

    // Tab = สลับมุมมองกล้อง 3 มิติ (FPS บุคคลที่ 1 <-> TPS บุคคลที่ 3)
    if (key === "Tab" || code === "Tab" || kc === 9) {
        e.preventDefault();
        if (window.Tactical3DRenderer) {
            const mode = window.Tactical3DRenderer.toggleCameraMode();
            announceToPlayer(mode === "fps" ? "มุมมองบุคคลที่ 1 (FPS)" : "มุมมองบุคคลที่ 3 (TPS)", false);
        }
        return;
    }

    // Enter = โต้ตอบกับโต๊ะผู้บัญชาการ / เปิดคลังแสง / ชุบชีวิตเพื่อนที่ตายครบ 1 นาที
    if (key === "Enter" || code === "Enter" || code === "NumpadEnter" || kc === 13) {
        e.preventDefault();
        interactCurrentTile();
        return;
    }

    // Slash (/) = เปิดช่องพิมพ์ข้อความเข้าทีม
    if (key === "/" || key === "ฝ" || (code === "Slash" && !e.shiftKey) || kc === 191) {
        e.preventDefault();
        openChatForm();
        return;
    }

    // 14. M ใช้ถุงเลือดเติมพลังชีวิต (200-400 HP) — แป้นไทยคือ ท/? (ไม่ชนกับ R=พ)
    if (code === "KeyM" || key === "m" || key === "M" || key === "ท" || key === "?" || kc === 77) {
        e.preventDefault();
        useBloodBag();
        return;
    }
});

let lastBtKeydownHandledTs = 0;

window.addEventListener("keyup", (e) => {
    const kc = e.keyCode || e.which || 0;
    if (e.code === "Space" || e.key === " " || kc === 32) {
        spaceHeld = false;
        stopAutoFireLoop();
    }
    if (e.code === "KeyG" || e.key === "g" || e.key === "G" || e.key === "เ" || e.key === "ฌ" || kc === 71) {
        const activeEl = document.activeElement;
        const activeTag = activeEl ? activeEl.tagName : "";
        if ((activeTag === "INPUT" || activeTag === "TEXTAREA") && (!activeEl || (activeEl.id !== "blind-bt-kbd-input" && activeEl.id !== "sighted-bt-kbd-input"))) return;
        if (!window.isVoiceMicLocked) {
            window.stopVoiceRecording();
        }
    }
});

function resolveClientStepSound(sfxName) {
    if (!sfxName) return `concretestep${Math.floor(Math.random() * 8) + 1}.ogg`;
    const s = sfxName.toLowerCase();
    if (s.includes("weedstep") || s.includes("grass")) {
        return `weedstep${Math.floor(Math.random() * 5) + 1}.ogg`;
    }
    if (s.includes("metalstep") || s.includes("metal")) {
        return `metalstep${Math.floor(Math.random() * 8) + 1}.ogg`;
    }
    if (s.includes("sandstep") || s.includes("sand")) {
        return `sandstep${Math.floor(Math.random() * 8) + 1}.ogg`;
    }
    if (s.includes("waterstep") || s.includes("shallow") || s.includes("water")) {
        return `waterstep${Math.floor(Math.random() * 8) + 1}.ogg`;
    }
    if (s.includes("stonestep") || s.includes("stone")) {
        return `stonestep${Math.floor(Math.random() * 5) + 1}.ogg`;
    }
    if (s.includes("concrete")) {
        return `concretestep${Math.floor(Math.random() * 8) + 1}.ogg`;
    }
    return sfxName;
}

function stepMove(action) {
    if (playerState && playerState.is_spectator) {
        spectatorPanMove(action);
        return;
    }
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    if (!playerState.alive || (playerState.hp || 0) <= 0) {
        let now = Date.now();
        if (now - lastWallHitTime > 500) {
            lastWallHitTime = now;
            playSFXPanned("error_beep.ogg", 0, 0.8);
            announceToPlayer("คุณหมดสติอยู่ ขยับไม่ได้! รอเพื่อนร่วมทีมมากด Enter ชุบชีวิต");
        }
        return;
    }
    if (playerState.is_spectator) return;
    let now = Date.now();
    if (now - lastStepTime < 90) return;
    lastStepTime = now;

    let deltaAngle = 0;
    if (action === "forward") deltaAngle = 0;
    else if (action === "backward") deltaAngle = 180;
    else if (action === "strafe_left") deltaAngle = -90;
    else if (action === "strafe_right") deltaAngle = 90;

    const moveAngle = ((playerState.angle + deltaAngle) % 360 + 360) % 360;
    const { dx, dy } = getDirectionDelta(moveAngle);
    const nx = playerState.x + dx;
    const ny = playerState.y + dy;

    // ตรวจสอบสิ่งกีดขวางในแผนที่ cache
    const targetTile = mapGridLookup.get(`${nx},${ny}`);
    const isWall = !targetTile || targetTile.where === "wall";
    const hasTargetBlocking = (worldTargets || []).some(t => t.alive && t.x === nx && t.y === ny);

    if (isWall || hasTargetBlocking) {
        if (now - lastWallHitTime > 260) {
            lastWallHitTime = now;
            const wallSfx = (targetTile && targetTile.sfx) ? targetTile.sfx : "wall.ogg";
            playSFXPanned(wallSfx, 0, 0.85);
            const wallDesc = (targetTile && targetTile.description) ? targetTile.description : "สิ่งกีดขวางหรือขอบแผนที่";
            announceToPlayer(`ติด ${wallDesc} ที่พิกัด (${nx}, ${ny}) ก้าวต่อไม่ได้`);
        }
        return;
    }

    // ช่องเดินได้: Client-side prediction เดินทันทีและเล่นเสียงทันทีที่ client (0ms delay!)
    playerState.x = nx;
    playerState.y = ny;
    inFlightMoves++;
    moveSeq++;
    const thisMoveSeq = moveSeq;

    let stepSfx = resolveClientStepSound(targetTile ? targetTile.sfx : "concretestep1.ogg");
    playSFXPanned(stepSfx, 0, 0.85);

    // หมายเหตุ: เสียง get.ogg เมื่อพบไอเทมตกบนพื้นจะเล่นจาก move_result ที่ยืนยันโดยเซิร์ฟเวอร์เท่านั้น
    // เพื่อป้องกันเสียง get.ogg หลอกในกรณีที่บอทหรือผู้เล่นอื่นเก็บไอเทมไปแล้ว

    // ส่งคำสั่งก้าวเดินไปยังเซิร์ฟเวอร์ก่อนอัปเดต UI/3D เพื่อไม่ให้ error ฝั่งภาพขัดขวางการซิงค์พิกัด!
    socket.emit("player_move", {
        action,
        seq: thisMoveSeq,
        room_id: currentRoomId,
        username: getCurrentUsername(),
        x: nx,
        y: ny,
        angle: playerState.angle
    });

    if (targetTile && targetTile.description) {
        if (targetTile.description !== currentTileDesc) {
            announceToPlayer(targetTile.description);
        }
        currentTileDesc = targetTile.description;
        currentTileWhere = targetTile.where;
    }
    try { syncDownedBeeSwarms(); } catch (e) {}
    try { updateHUD(); } catch (e) {}
    try { drawRadarCanvas(); } catch (e) {}
    if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.updatePlayerCoords === "function") {
        try { window.Tactical3DRenderer.updatePlayerCoords(nx, ny); } catch (e) {}
    }
}

function triggerFire(isHeld = false) {
    if (isAnyRoundLocked()) {
        if (!isHeld) notifyRoundLockout();
        stopAutoFireLoop();
        return;
    }
    if (currentRoomId && currentRoomId !== "command_hq" && currentRoomId !== "default" && currentRoomStatus === "waiting") {
        // ขอซิงค์สถานะห้องจากเซิร์ฟเวอร์ทันที เผื่อเจ้าของห้องเพิ่งกดเริ่มเกมไปแล้ว
        if (typeof socket !== "undefined" && socket.connected) {
            socket.emit("heartbeat", { room_id: currentRoomId, username: getCurrentUsername(), room_status: currentRoomStatus });
        }
        if (!isHeld) {
            playSFXPanned("error_beep.ogg", 0, 0.8);
            announceToPlayer("โหมดสำรวจแผนที่: คุณยังไม่สามารถยิงปืนได้ (รอเจ้าของห้องกดเริ่มออกปฏิบัติการ)");
        }
        return;
    }
    socket.emit("fire_weapon", {
        is_held: isHeld,
        room_id: currentRoomId,
        username: getCurrentUsername(),
        x: playerState.x,
        y: playerState.y,
        angle: playerState.angle
    });
}

function startAutoFireLoop() {
    stopAutoFireLoop();
    const curW = getCurrentWeapon();
    if (!curW || curW.mode !== "auto") return;
    const intervalMs = Math.max(120, curW.delay_ms || 180);
    autoFireInterval = setInterval(() => {
        if (!spaceHeld) {
            stopAutoFireLoop();
            return;
        }
        const w = getCurrentWeapon();
        if (!w || w.mode !== "auto" || playerState.is_reloading) return;
        triggerFire(true);
    }, intervalMs);
}

function stopAutoFireLoop() {
    if (autoFireInterval) {
        clearInterval(autoFireInterval);
        autoFireInterval = null;
    }
}

// ==========================================
//  STATUS CHECKS (A, Z, C, H)
// ==========================================
function checkMagazine() {
    const w = getCurrentWeapon();
    if (!w || w.empty) {
        announceToPlayer(`สล็อต ${playerState.current_slot} ว่างเปล่า ยังไม่มีอาวุธ`);
        return;
    }
    if (!w.requires_ammo) {
        announceToPlayer(`${w.thai_name} เป็นอาวุธระยะประชิด ไม่ต้องใช้แม็กกาซีน`);
        return;
    }
    playSFXPanned("getbullet.ogg", 0, 0.55);
    const mags = w.max_ammo > 0 ? Math.floor(w.reserve_ammo / w.max_ammo) : 0;
    const rem = w.max_ammo > 0 ? (w.reserve_ammo % w.max_ammo) : 0;
    if (rem > 0) {
        announceToPlayer(`แม็กกาซีนสำรอง ${mags} แม็ก กับอีก ${rem} นัด รวมกระสุนสำรองทั้งหมด ${w.reserve_ammo} นัด (${w.bullet_thai}, ความจุแม็กละ ${w.max_ammo} นัด)`);
    } else {
        announceToPlayer(`แม็กกาซีนสำรอง ${mags} แม็ก รวมกระสุนสำรองทั้งหมด ${w.reserve_ammo} นัด (${w.bullet_thai}, ความจุแม็กละ ${w.max_ammo} นัด)`);
    }
}

function checkChamber() {
    const w = getCurrentWeapon();
    if (!w || w.empty) {
        announceToPlayer(`สล็อต ${playerState.current_slot} ว่างเปล่า ยังไม่มีอาวุธ`);
        return;
    }
    if (!w.requires_ammo) {
        announceToPlayer(`${w.thai_name} เป็นอาวุธระยะประชิด ไม่มีรังเพลิง`);
        return;
    }
    if (w.chamber_ammo <= 0) {
        playSFXPanned(w.empty_sfx || "revolverempty.ogg", 0, 0.85);
        announceToPlayer(`รังเพลิงว่างเปล่า 0 ทับ ${w.max_ammo} นัด กด R เพื่อบรรจุกระสุน`);
    } else {
        announceToPlayer(`กระสุนในรังเพลิง ${w.chamber_ammo} ทับ ${w.max_ammo} นัด`);
    }
}

function checkCoordinates() {
    // ปุ่ม C: เช็คพิกัด x y z และทิศทาง เช่น 5 5 0 ทิศเหนือ
    const dirName = getDirectionName(playerState.angle);
    const z = playerState.z !== undefined ? playerState.z : 0;
    announceToPlayer(`${playerState.x} ${playerState.y} ${z} ${dirName}`);
}

function checkHP() {
    // ปุ่ม H: เช็คเลือด HP
    const pct = Math.round((playerState.hp / (playerState.max_hp || 1000)) * 100);
    const bags = playerState.blood_bags !== undefined ? playerState.blood_bags : 10;
    announceToPlayer(`พลังชีวิต (HP) ปัจจุบัน ${playerState.hp} ทับ ${playerState.max_hp} (${pct} เปอร์เซ็นต์) | ถุงเลือดสำรอง ${bags} ถุง (กด M เพื่อใช้เติมเลือด)`);
}

function useBloodBag() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    if (playerState.is_spectator) {
        announceToPlayer("โหมดรับชมการต่อสู้ ไม่สามารถใช้ไอเทมได้");
        return;
    }
    if (playerState.alive === false) {
        announceToPlayer("คุณหมดสติอยู่ รอเพื่อนร่วมทีมกด Enter ชุบชีวิต");
        return;
    }
    const curHp = playerState.hp !== undefined ? playerState.hp : 1000;
    const maxHp = playerState.max_hp !== undefined ? playerState.max_hp : 1000;
    if (curHp >= maxHp) {
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer(`พลังชีวิตของคุณเต็มอยู่แล้ว (${curHp}/${maxHp} HP) ไม่สามารถใช้ถุงเลือดได้`);
        return;
    }
    const bags = playerState.blood_bags !== undefined ? playerState.blood_bags : 10;
    if (bags <= 0) {
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer("คุณไม่มีถุงเลือดเหลืออยู่! ตามหาถุงเลือดที่ตกตามพื้นสมรภูมิ");
        return;
    }
    socket.emit("use_blood_bag");
}
window.useBloodBag = useBloodBag;

function checkLevelAndExp() {
    // ปุ่ม L: เช็คเลเวล (Level) และค่าประสบการณ์ (EXP) ในการขึ้นเลเวลถัดไป
    const lvl = playerState.level || 1;
    const exp = playerState.exp || 0;
    const maxExp = playerState.max_exp || 100;
    const needed = Math.max(0, maxExp - exp);
    announceToPlayer(
        `ระดับเลเวลปัจจุบัน: เลเวล ${lvl}, ค่าประสบการณ์ ${exp} ทับ ${maxExp} ` +
        `(ต้องการค่าประสบการณ์อีก ${needed} หน่วย เพื่อขึ้นเลเวล ${lvl + 1})`
    );
}

// ==========================================
//  3D AUDIO BEACON TRACKING SYSTEM (I = ไอเทม, P = คน, V = สถานที่, D = เช็คระยะทาง)
// ==========================================
function resolveTrackedCoords(target) {
    if (!target) return null;
    if (target.kind === "player") {
        const liveP = otherPlayers.find(p => p.username === target.id);
        if (liveP) {
            target.x = liveP.x;
            target.y = liveP.y;
            target.alive = liveP.alive;
            return { x: liveP.x, y: liveP.y, alive: liveP.alive };
        }
        // คงพิกัดและสถานะล่าสุดไว้เสมอ แม้อยู่ระหว่างซิงค์ แทรคจะไม่หลุด
        return { x: target.x, y: target.y, alive: target.alive !== undefined ? target.alive : true };
    }
    if (target.kind === "item") {
        const liveIt = groundItems.find(it => it.uid === target.id);
        if (liveIt) {
            target.x = liveIt.x;
            target.y = liveIt.y;
            return { x: liveIt.x, y: liveIt.y, alive: true };
        }
        return { x: target.x, y: target.y, alive: true };
    }
    return { x: target.x, y: target.y, alive: true };
}

function formatRelativeSteps(tx, ty) {
    const { forwardSteps, rightSteps } = getRelativeStepOffsets(tx, ty);
    if (forwardSteps === 0 && rightSteps === 0) {
        return "ตรงจุดนี้ 0 ก้าว (กด Enter หรือ F เพื่อเก็บ)";
    }

    const parts = [];
    if (forwardSteps > 0) {
        parts.push(`หน้า ${forwardSteps}`);
    } else if (forwardSteps < 0) {
        parts.push(`หลัง ${Math.abs(forwardSteps)}`);
    }

    if (rightSteps < 0) {
        parts.push(`ซ้าย ${Math.abs(rightSteps)}`);
    } else if (rightSteps > 0) {
        parts.push(`ขวา ${rightSteps}`);
    }

    return parts.join(" ");
}

function startEnemyBeaconLoop() {
    if (enemyBeaconInterval) clearInterval(enemyBeaconInterval);
    enemyBeaconInterval = setInterval(() => {
        if (!playerState.alive) return;
        const enemies = otherPlayers.filter(p => p.team !== playerState.team && p.alive && (p.hp || 0) > 0);
        if (enemies.length === 0) return;

        // เรียงลำดับศัตรูจากใกล้ไปไกล (ส่งเสียงบีคอนเฉพาะศัตรูที่อยู่ในระยะ <= 35 ก้าว)
        const sortedEnemies = [...enemies].sort((a, b) => {
            const da = Math.hypot(a.x - playerState.x, a.y - playerState.y);
            const db = Math.hypot(b.x - playerState.x, b.y - playerState.y);
            return da - db;
        }).slice(0, 3);

        sortedEnemies.forEach((enemy, idx) => {
            const sp = calculateSpatialPanVol(enemy.x, enemy.y, playerState.x, playerState.y, playerState.angle, 35.0);
            if (sp.vol > 0) {
                const maxHp = Math.max(1, enemy.max_hp || 1000);
                const hpRatio = Math.max(0.0, Math.min(1.0, (enemy.hp || 0) / maxHp));
                // ยิ่งศัตรูเลือดน้อย เสียงบี๊บ (Pitch / playbackRate) จะยิ่งสูงขึ้นอย่างชัดเจน (1.00 -> 1.90)
                const isInLineOfSight = (sp.rightSteps === 0 && sp.forwardSteps > 0);
                const pitch = (isInLineOfSight ? 1.12 : 1.0) + (1.0 - hpRatio) * 0.85;
                // ความดังแปรผันตามระยะห่างจริงของศัตรู (ถ้าอยู่ไกล 30 ก้าวจะเบามาก ถ้าอยู่ใกล้ 5 ก้าวจะดังชัด)
                const volActual = isInLineOfSight ? (sp.vol * 0.82) : (sp.vol * 0.62);
                setTimeout(() => {
                    playSFXPanned("beep.ogg", sp.pan, volActual, pitch);
                }, idx * 140);
            }
        });
    }, 1050);
}

function startTrackingTarget(target) {
    trackedTarget = target;
    const coords = resolveTrackedCoords(trackedTarget) || { x: target.x, y: target.y, alive: true };
    const sp = calculateSpatialPanVol(coords.x, coords.y, playerState.x, playerState.y, playerState.angle, 130.0);
    const isStraightAhead = (sp.rightSteps === 0 && sp.forwardSteps > 0);
    const isOnSpot = (sp.rightSteps === 0 && sp.forwardSteps === 0);
    const isDead = (target.kind === "player" && coords.alive === false);
    playTrackerTone3D(sp.pan, sp.vol, isStraightAhead, isOnSpot, sp.dist, isDead);

    const relText = formatRelativeSteps(coords.x, coords.y);
    announceToPlayer(`แทรค ${target.name} (${relText})`);
    if (target && target.kind === "player" && target.id && currentRoomStatus === "playing" && !playerState.is_spectator) {
        socket.emit("track_target", {
            room_id: currentRoomId,
            username: getCurrentUsername(),
            target_username: target.id
        });
    }
    drawRadarCanvas();
}

function stopTrackingTarget(announce = true) {
    const hadTarget = trackedTarget;
    trackedTarget = null;
    if (announce && hadTarget) {
        playSFXPanned("weedscuff.ogg", 0, 0.7);
        announceToPlayer(`ยกเลิกแทรค`);
    }
    drawRadarCanvas();
}

function checkTrackedDistance() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    if (!trackedTarget) {
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer("ยังไม่ได้แทรค");
        return;
    }
    const coords = resolveTrackedCoords(trackedTarget);
    if (!coords) {
        announceToPlayer(`แทรค ${trackedTarget.name}: ไม่พบตำแหน่ง`);
        return;
    }
    // คำนวณทิศทางและระยะห่างจริงจากพิกัดของคน/ไอเทม/สถานที่ที่เราแทรคอยู่
    const sp = calculateSpatialPanVol(coords.x, coords.y, playerState.x, playerState.y, playerState.angle, 130.0);
    const isStraightAhead = (sp.rightSteps === 0 && sp.forwardSteps > 0);
    const isOnSpot = (sp.rightSteps === 0 && sp.forwardSteps === 0);
    const isDead = (trackedTarget.kind === "player" && coords.alive === false);

    // เล่นเสียงบี๊บจากตำแหน่งระยะจริง (ห่าง 50 ก้าวจะเบาอยู่ไกลลิบๆ และหากคนที่แทรคตายแล้วจะเปลี่ยนเป็นเสียงโทนต่ำลง!)
    playTrackerTone3D(sp.pan, sp.vol, isStraightAhead, isOnSpot, sp.dist, isDead);
    const relText = formatRelativeSteps(coords.x, coords.y);
    announceToPlayer(isDead ? `ตายแล้ว ${relText}` : relText);
}

function openTrackItemsMenu() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    const items = [];
    if (trackedTarget) {
        items.push({
            title: `ยกเลิกการแทรคเป้าหมายปัจจุบัน (${trackedTarget.name})`,
            subtitle: "ล้างเป้าหมายที่แทรคไว้",
            action: () => { closeMenu(); stopTrackingTarget(true); }
        });
    }

    const sortedItems = [...groundItems].sort((a, b) => {
        const da = Math.abs(a.x - playerState.x) + Math.abs(a.y - playerState.y);
        const db = Math.abs(b.x - playerState.x) + Math.abs(b.y - playerState.y);
        return da - db;
    });

    if (sortedItems.length === 0) {
        announceToPlayer("สแกนไอเทม (I): ไม่พบไอเทมตกอยู่บนพื้นในขณะนี้");
        return;
    }

    sortedItems.forEach(it => {
        const rel = formatRelativeSteps(it.x, it.y);
        items.push({
            title: `${it.name} — ${rel}`,
            subtitle: `พิกัด (${it.x}, ${it.y}) | กด Enter เพื่อแทรค แล้วกด D เพื่อฟังเสียงบี๊บและเช็คระยะทาง`,
            action: () => {
                closeMenu();
                startTrackingTarget({
                    kind: "item",
                    id: it.uid,
                    name: it.name,
                    x: it.x,
                    y: it.y,
                    sfx: "beep.ogg"
                });
            }
        });
    });

    openAccessibleMenu(`สแกนไอเทมบนพื้นรอบตัว (${sortedItems.length} ชิ้น — เลือกแล้วกด Enter เพื่อแทรค, กด D ฟังเสียงบี๊บเช็คระยะ)`, items);
}

function openTrackPlayersMenu() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    const items = [];
    if (trackedTarget) {
        items.push({
            title: `⏹ ยกเลิกการแทรคเป้าหมายปัจจุบัน (${trackedTarget.name})`,
            subtitle: "ล้างเป้าหมายที่แทรคไว้",
            action: () => { closeMenu(); stopTrackingTarget(true); }
        });
    }

    if (otherPlayers.length === 0) {
        announceToPlayer("สแกนคนรอบตัว (P): ไม่พบผู้เล่นหรือบอทคนอื่นในสมรภูมิ");
        return;
    }

    const sortedPlayers = [...otherPlayers].sort((a, b) => {
        const aDownedMate = (a.team === playerState.team && !a.alive) ? 0 : 1;
        const bDownedMate = (b.team === playerState.team && !b.alive) ? 0 : 1;
        if (aDownedMate !== bDownedMate) return aDownedMate - bDownedMate;
        const da = Math.abs(a.x - playerState.x) + Math.abs(a.y - playerState.y);
        const db = Math.abs(b.x - playerState.x) + Math.abs(b.y - playerState.y);
        return da - db;
    });

    sortedPlayers.forEach(p => {
        const sameTeam = p.team === playerState.team;
        const rel = formatRelativeSteps(p.x, p.y);
        const waitSec = p.revive_wait_sec || 0;
        const teamName = p.team === "bravo" ? "ผู้ก่อการร้าย" : "หน่วยรบพิเศษ";
        const icon = p.alive ? (p.team === "bravo" ? "⚫ " : "🟢 ") : "";
        const roleTag = sameTeam
            ? (!p.alive ? (waitSec > 0 ? ` [รอชุบอีก ${waitSec} วิ]` : " [พร้อมชุบชีวิต!]") : "")
            : (!p.alive ? " [ข้าศึกเสียชีวิต]" : "");
        const statusTxt = p.alive
            ? `HP ${p.hp}/${p.max_hp} | ถือ ${p.weapon_name}`
            : (sameTeam ? (waitSec > 0 ? `ต้องรอครบ 1 นาที (อีก ${waitSec} วินาที) จึงจะกด Enter ชุบชีวิตได้` : "เดินไปที่พิกัดนี้แล้วกด Enter เพื่อชุบชีวิต!") : "หมดสติ");
        items.push({
            title: `${icon}${p.username}(${teamName})${roleTag} — ${rel}`,
            subtitle: `พิกัด (${p.x}, ${p.y}) | ${statusTxt} | กด Enter เพื่อแทรค แล้วกด D ฟังเสียงบี๊บเช็คระยะ`,
            action: () => {
                closeMenu();
                startTrackingTarget({
                    kind: "player",
                    id: p.username,
                    name: `${p.username}(${teamName})`,
                    x: p.x,
                    y: p.y,
                    sfx: "beep.ogg"
                });
            }
        });
    });

    openAccessibleMenu(` สแกนคนรอบตัว (${sortedPlayers.length} นาย — เลือกแล้วกด Enter เพื่อแทรค, กด D ฟังเสียงบี๊บเช็คระยะ)`, items);
}

function openTrackLocationsMenu() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    const items = [];
    if (trackedTarget) {
        items.push({
            title: `ยกเลิกการแทรคเป้าหมายปัจจุบัน (${trackedTarget.name})`,
            subtitle: "ล้างเป้าหมายที่แทรคไว้",
            action: () => { closeMenu(); stopTrackingTarget(true); }
        });
    }

    const sortedLandmarks = [...mapLandmarks].sort((a, b) => {
        const da = Math.abs(a.x - playerState.x) + Math.abs(a.y - playerState.y);
        const db = Math.abs(b.x - playerState.x) + Math.abs(b.y - playerState.y);
        return da - db;
    });

    sortedLandmarks.forEach(loc => {
        const rel = formatRelativeSteps(loc.x, loc.y);
        items.push({
            title: `${loc.name} — ${rel}`,
            subtitle: `พิกัด (${loc.x}, ${loc.y}) | ${loc.desc || ""} | กด Enter เพื่อแทรค แล้วกด D ฟังเสียงบี๊บเช็คระยะ`,
            action: () => {
                closeMenu();
                startTrackingTarget({
                    kind: "location",
                    id: loc.id,
                    name: loc.name,
                    x: loc.x,
                    y: loc.y,
                    sfx: "beep.ogg"
                });
            }
        });
    });

    openAccessibleMenu(`สแกนสถานที่สำคัญในสมรภูมิ 100x100 (${sortedLandmarks.length} แห่ง — เลือกแล้วกด Enter เพื่อแทรค, กด D ฟังเสียงบี๊บเช็คระยะ)`, items);
}

// ==========================================
//  INTERACTION & ACCESSIBLE MENU SYSTEM
// ==========================================
let newTeamConfig = {
    name: "",
    teamSide: "alpha",
    hasPassword: false,
    password: ""
};

function pickupGroundItem() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    if (playerState && playerState.is_spectator) {
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer("โหมดรับชมการต่อสู้ ไม่สามารถเก็บไอเทมได้");
        return;
    }
    if (playerState && (playerState.alive === false || (playerState.hp || 0) <= 0)) {
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer("คุณหมดสติอยู่ ไม่สามารถเก็บไอเทมได้! รอเพื่อนร่วมทีมกด Enter ชุบชีวิต");
        return;
    }
    if (currentRoomId && currentRoomId !== "command_hq" && currentRoomId !== "default" && currentRoomStatus === "waiting") {
        if (typeof socket !== "undefined" && socket.connected) {
            socket.emit("heartbeat", { room_id: currentRoomId, username: getCurrentUsername(), room_status: currentRoomStatus });
        }
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer("โหมดสำรวจแผนที่: คุณยังไม่สามารถเก็บไอเทมได้ (รอเจ้าของห้องกดเริ่มออกปฏิบัติการ)");
        return;
    }

    let targetUid = null;
    const itemsHere = (groundItems || []).filter(it => it.active !== false && it.x === playerState.x && it.y === playerState.y);
    if (itemsHere.length > 0) {
        targetUid = itemsHere[0].uid;
    } else if (trackedTarget && trackedTarget.kind === "item") {
        const it = (groundItems || []).find(g => g.active !== false && g.uid === trackedTarget.id);
        if (it && Math.abs(it.x - playerState.x) <= 1 && Math.abs(it.y - playerState.y) <= 1) {
            targetUid = it.uid;
        }
    } else {
        const adjacentItem = (groundItems || []).find(it => it.active !== false && Math.abs(it.x - playerState.x) <= 1 && Math.abs(it.y - playerState.y) <= 1);
        if (adjacentItem) {
            targetUid = adjacentItem.uid;
        }
    }

    socket.emit("pickup_item", {
        room_id: currentRoomId,
        username: getCurrentUsername(),
        uid: targetUid,
        x: playerState.x,
        y: playerState.y
    });
}
window.pickupGroundItem = pickupGroundItem;

function interactCurrentTile() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    // 0. โหมดรับชม (Spectator) เมื่อกด Enter ให้เปิดเมนูรับชมเสมอ
    if (playerState && playerState.is_spectator) {
        openSpectatorMenu();
        return;
    }

    // 1. ชุบชีวิตเพื่อนร่วมทีมที่นอนหมดสติอยู่บนพิกัดเดียวกัน
    const downedTeammatesHere = otherPlayers.filter(
        p => p.team === playerState.team && !p.alive && p.x === playerState.x && p.y === playerState.y
    );
    if (downedTeammatesHere.length > 0) {
        socket.emit("revive_teammate");
        return;
    }

    // 2. ถ้ามีไอเทมบนพื้นและต้องการเก็บ (กด Enter หรือ F)
    let targetUid = null;
    let targetItem = null;

    // กรองไอเทมบนพิกัดเดียวกันก่อน
    const itemsHere = groundItems.filter(it => it.x === playerState.x && it.y === playerState.y);
    if (itemsHere.length > 0) {
        targetItem = itemsHere[0];
        targetUid = targetItem.uid;
    } else if (trackedTarget && trackedTarget.kind === "item") {
        // ถ้ากำลังแทรคไอเทมอยู่ และอยู่ในระยะไม่เกิน 1 ช่อง ให้เก็บไอเทมที่แทรคได้ทันที
        const it = groundItems.find(g => g.uid === trackedTarget.id);
        if (it && Math.abs(it.x - playerState.x) <= 1 && Math.abs(it.y - playerState.y) <= 1) {
            targetItem = it;
            targetUid = it.uid;
        }
    } else {
        // หรือถ้ามีไอเทมอยู่รอบข้างในระยะ 1 ช่อง
        const adjacentItem = groundItems.find(it => Math.abs(it.x - playerState.x) <= 1 && Math.abs(it.y - playerState.y) <= 1);
        if (adjacentItem) {
            targetItem = adjacentItem;
            targetUid = adjacentItem.uid;
        }
    }

    if (targetItem) {
        if (currentRoomId && currentRoomId !== "command_hq" && currentRoomId !== "default" && currentRoomStatus === "waiting") {
            if (typeof socket !== "undefined" && socket.connected) {
                socket.emit("heartbeat", { room_id: currentRoomId, username: getCurrentUsername(), room_status: currentRoomStatus });
            }
            playSFXPanned("error_beep.ogg", 0, 0.8);
            announceToPlayer("โหมดสำรวจแผนที่: คุณยังไม่สามารถเก็บไอเทมได้ (รอเจ้าของห้องกดเริ่มออกปฏิบัติการ)");
            return;
        }
        socket.emit("pickup_item", {
            room_id: currentRoomId,
            username: getCurrentUsername(),
            uid: targetUid,
            x: playerState.x,
            y: playerState.y
        });
        return;
    }

    // 3. กด Enter เปิดเมนูออกปฏิบัติการหลัก (ไม่มีคลังแสงอาวุธแล้ว ให้เก็บปืนตามพื้นเอง)
    openOperationsMainMenu();
}

function announceSpectatorScore() {
    announceMatchScores();
}

function announceSpectatorRoster() {
    const all = [playerState, ...(otherPlayers || [])].filter(p => !p.is_spectator);
    const aList = all.filter(p => p.team === "alpha");
    const bList = all.filter(p => p.team === "bravo");
    const aNames = aList.map(p => `${p.username}${p.alive ? '' : '(หมดสติ)'}`).join(", ") || "ไม่มี";
    const bNames = bList.map(p => `${p.username}${p.alive ? '' : '(หมดสติ)'}`).join(", ") || "ไม่มี";
    announceToPlayer(`รายชื่อฝ่ายทหาร: ${aNames} | ฝ่ายผู้ก่อการร้าย: ${bNames}`);
}

function openSpectatorFollowMenu() {
    const { alpha, bravo } = getSpectatorSortedTeams();
    const items = [];
    const pushTeam = (list, teamLabel, startSlot) => {
        list.forEach((m, idx) => {
            const isAlive = m.alive !== false && (m.hp || 0) > 0;
            const roleTag = m.is_bot ? "บอท" : (m.bot_takeover ? "บอทแทน" : "ผู้เล่นจริง");
            const stTxt = isAlive ? `HP ${Math.round(m.hp || 0)}/${m.max_hp || 1000}` : "หมดสติ";
            const followingMark = (spectatorViewState.mode === "follow" && spectatorViewState.followTarget === m.username) ? " — กำลังจ้องอยู่" : "";
            items.push({
                hotkey: String(startSlot + idx),
                title: `จ้อง ${m.username} (${teamLabel} • ${roleTag})${followingMark}`,
                subtitle: `${stTxt} พิกัด (${m.x}, ${m.y}) — ย้ายกล้องและจุดรับเสียง 3 มิติไปติดตัวคนนี้`,
                action: () => {
                    closeMenu(true);
                    spectatorFollowPlayer(m.username);
                }
            });
        });
    };
    pushTeam(alpha, "หน่วยรบพิเศษ", 1);
    pushTeam(bravo, "ผู้ก่อการร้าย", 5);

    if (items.length === 0) {
        announceToPlayer("ยังไม่มีผู้เล่นหรือบอทในสมรภูมิขณะนี้");
        return;
    }
    items.push({
        hotkey: "0",
        title: "โหมดแพนกล้องอิสระ",
        subtitle: "ปลดล็อกออกจากตัวละครเพื่อแพนกล้องและจุดรับเสียงไปดูรอบแผนที่",
        action: () => {
            closeMenu(true);
            spectatorSetFreeMode(true);
        }
    });
    items.push({
        title: "กลับเมนูควบคุมผู้ชม",
        subtitle: "ย้อนกลับหน้าหลักของโหมดผู้ชม",
        action: () => openSpectatorMenu()
    });
    openAccessibleMenu("เลือกตัวละครที่ต้องการจ้องดูและรับฟังเสียง", items);
}
window.openSpectatorFollowMenu = openSpectatorFollowMenu;

let _botDemoStarting = false;
async function startBotExhibitionSpectatorDemo() {
    if (_botDemoStarting) return;
    _botDemoStarting = true;
    playSFXPanned("online.ogg", 0, 0.85);
    announceToPlayer("กำลังสร้างห้องศึกบอท 4 ต่อ 4 สู้กันเอง และย้ายคุณเข้าสู่โหมดผู้ชม...", false);
    try {
        const resp = await fetch(getAppUrl("/api/demo_bot_spectator"), {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: getCurrentUsername() })
        });
        const data = await resp.json();
        if (resp.ok && data && data.status === "success" && data.redirect) {
            try { localStorage.setItem("pk_current_room_id", data.room_id || ""); } catch (e) {}
            window.location.href = getAppUrl(data.redirect);
            return;
        }
        playSFXPanned("error_beep.ogg", 0, 0.85);
        announceToPlayer((data && data.msg) || "ไม่สามารถสร้างห้องสาธิตบอท 4 ต่อ 4 ได้");
    } catch (err) {
        playSFXPanned("error_beep.ogg", 0, 0.85);
        announceToPlayer("เกิดข้อผิดพลาดในการเชื่อมต่อเพื่อสร้างห้องสาธิตบอท 4 ต่อ 4");
    } finally {
        _botDemoStarting = false;
    }
}
window.startBotExhibitionSpectatorDemo = startBotExhibitionSpectatorDemo;

function openSpectatorMenu() {
    ensureAudioContext();
    const curModeDesc = spectatorViewState.mode === "follow" && spectatorViewState.followTarget
        ? `กำลังจ้อง ${spectatorViewState.followTarget}`
        : `กล้องอิสระ (${spectatorViewState.x}, ${spectatorViewState.y})`;
    const camLabel = spectatorViewState.cameraView === "fps" ? "บุคคลที่หนึ่ง" : (spectatorViewState.cameraView === "drone" ? "โดรนมุมสูง" : "ตามหลัง");
    const lastActTxt = spectatorViewState.lastAction
        ? `${spectatorViewState.lastAction.zone} (${spectatorViewState.lastAction.x}, ${spectatorViewState.lastAction.y})`
        : "ยังไม่มีจุดปะทะล่าสุด";

    const items = [
        {
            title: "จ้องดูตัวละคร (เลือกผู้เล่นหรือบอท)",
            subtitle: `เลือกทหารหรือบอทที่ต้องการติดตามทั้งภาพ 3 มิติและจุดรับเสียง (${curModeDesc})`,
            action: () => openSpectatorFollowMenu()
        },
        {
            title: "โหมดแพนกล้องอิสระ",
            subtitle: "กดลูกศรเพื่อแพนกล้องและหูไปตามพิกัดต่างๆ แบบไร้เสียงเดินและทะลุกำแพงได้",
            action: () => {
                closeMenu(true);
                spectatorSetFreeMode(true);
            }
        },
        {
            title: "วาร์ปไปจุดปะทะล่าสุด",
            subtitle: `ย้ายกล้องและจุดรับเสียงไปจุดยิงล่าสุดทันที: ${lastActTxt} (คีย์ลัด Space)`,
            action: () => {
                closeMenu(true);
                spectatorJumpToLastAction();
            }
        },
        {
            title: `สลับมุมกล้อง 3 มิติ (ปัจจุบัน: ${camLabel})`,
            subtitle: "สลับระหว่างมุมมองตามหลังตัวละคร, บุคคลที่หนึ่ง, และโดรนมุมสูง (คีย์ลัด Tab)",
            action: () => {
                closeMenu(true);
                spectatorCycleCameraView();
            }
        },
        {
            title: "ตรวจสอบคะแนนและผู้รอดชีวิต",
            subtitle: "ฟังผลคะแนนรอบ ปริมาณผู้รอดชีวิต และรายชื่อทหารทั้งสองฝ่าย",
            action: () => {
                announceSpectatorLocationAndScore();
            }
        },
        {
            title: casterVoiceSystem.enabled ? "เสียงพากย์สด Esports: เปิดอยู่ (กด Enter เพื่อปิด / ปุ่ม M)" : "เสียงพากย์สด Esports: ปิดอยู่ (กด Enter เพื่อเปิด / ปุ่ม M)",
            subtitle: "สลับเปิดหรือปิดเสียงนักพากย์สดในโหมดผู้ชม",
            action: () => {
                closeMenu(true);
                casterVoiceSystem.toggleMute();
            }
        },
        {
            title: "ออกจากโหมดรับชม กลับห้องบัญชาการทหาร",
            subtitle: "ออกจากห้องนี้และกลับไปยังห้องบัญชาการทหารทันที",
            action: async () => {
                closeMenu();
                announceToPlayer("กำลังออกจากโหมดรับชม กลับสู่ห้องบัญชาการทหาร...");
                try {
                    await fetch("/api/leave_room", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ room_id: currentRoomId, username: playerState.username })
                    });
                } catch (e) {}
                const specBanner = document.getElementById("spectator-banner");
                if (specBanner) specBanner.style.display = "none";
                const specHud = document.getElementById("spectator-broadcast-hud");
                if (specHud) specHud.style.display = "none";
                switchMapRoom("command_hq");
            }
        }
    ];

    openAccessibleMenu(`ศูนย์ควบคุมผู้ชม — ${curModeDesc}`, items);
}
window.openSpectatorMenu = openSpectatorMenu;

function openWaitingMatchMenu() {
    const isCreator = isRoomCreator;

    // ระหว่างปฏิบัติการเริ่มรบแล้ว (playing): กด Enter เปิดเมนูให้มีเฉพาะถอนกำลังออกจากสมรภูมิเท่านั้น
    if (currentRoomStatus === "playing") {
        const battleItems = [
            {
                title: " ถอนกำลังออกจากสมรภูมิ",
                subtitle: "ออกจากสมรภูมินี้และกลับสู่ห้องบัญชาการทหาร (Command HQ)",
                action: async () => {
                    const conf = confirm("คุณต้องการถอนกำลังออกจากสมรภูมินี้และกลับห้องบัญชาการทหารหรือไม่?");
                    if (!conf) return;
                    closeMenu();
                    announceToPlayer("ถอนกำลังออกจากสมรภูมิเรียบร้อย กำลังกลับสู่ห้องบัญชาการทหาร...");
                    try {
                        await fetch(getAppUrl("/api/leave_room"), {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ room_id: currentRoomId, username: getCurrentUsername() })
                        });
                    } catch (e) {}
                    switchMapRoom("command_hq");
                }
            },
            {
                title: " ปิดเมนู (ESC)",
                subtitle: "กลับเข้าสู่การรบต่อ",
                action: () => { closeMenu(); }
            }
        ];
        openAccessibleMenu(" เมนูระหว่างปฏิบัติการ", battleItems);
        return;
    }

    const items = [];

    if (isCreator) {
        items.push({
            title: " [เจ้าของห้อง] เริ่มออกปฏิบัติการ 4v4 ทันที (กด G / Enter)",
            subtitle: "กด Enter เพื่อเติมบอท 4v4 ให้อัตโนมัติ และเริ่มรอบที่ 1 ทันที สมาชิกทุกคนในห้องจะเริ่มรบพร้อมกัน",
            action: () => { closeMenu(); hostStartMatchNow(); }
        });
        items.push({
            title: " เติมบอทให้เต็มทั้งสองฝ่าย (4v4) ล่วงหน้า",
            subtitle: "เติมบอทเข้าประจำการทั้งฝ่ายหน่วยรบพิเศษและผู้ก่อการร้ายให้ครบ 4v4 ก่อนเริ่มรบ",
            action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "autofill_4v4", room_id: currentRoomId }); }
        });
        items.push({
            title: " ลบบอททั้งหมดออกจากห้อง",
            subtitle: "ลบบอทออกทั้งหมด เหลือเฉพาะผู้เล่นจริง",
            action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "clear_bots", room_id: currentRoomId }); }
        });
    } else {
        items.push({
            title: `⏳ สถานะ: กำลังรอเจ้าของห้อง (${currentRoomCreator}) กดเริ่มการรบ`,
            subtitle: "คุณสามารถเดินสำรวจแผนที่ ซ้อมยิงหุ่นเป้า หรือเปลี่ยนมุมมองได้",
            action: () => { announceToPlayer(`อยู่ในสมรภูมิจริง กำลังรอเจ้าของห้อง ${currentRoomCreator} กดเริ่มการรบ 4v4`); }
        });
    }

    const myTeamName = playerState.team === "bravo" ? "ผู้ก่อการร้าย" : "หน่วยรบพิเศษ (ทหาร)";
    const otherTeamName = playerState.team === "bravo" ? "หน่วยรบพิเศษ (ทหาร)" : "ผู้ก่อการร้าย";
    items.push({
        title: ` สลับฝ่ายของคุณ (ปัจจุบันสังกัด: ${myTeamName})`,
        subtitle: `กด Enter เพื่อย้ายไปสังกัดฝ่าย ${otherTeamName}`,
        action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "switch_team", room_id: currentRoomId }); }
    });

    items.push({
        title: " โปรไฟล์ทหาร / เปลี่ยนชื่อ / เปลี่ยนโหมด",
        subtitle: "เปลี่ยนรหัสเรียกขาน หรือโหมดควบคุม (คอมพิวเตอร์ / คนตาบอด / สายตาปกติ)",
        action: () => { openProfileMenu(); }
    });

    if (isCreator) {
        items.push({
            title: " ถอนกำลัง / ยกเลิกปฏิบัติการ (ยุบทีม)",
            subtitle: "ยุบทีมนี้และพาสมาชิกทุกคนกลับสู่ห้องบัญชาการทหาร (Command HQ)",
            action: async () => {
                const conf = confirm("คุณเป็นเจ้าของห้อง แน่ใจหรือไม่ว่าต้องการยกเลิกปฏิบัติการและยุบทีมนี้?");
                if (!conf) return;
                closeMenu();
                announceToPlayer("ยกเลิกปฏิบัติการเรียบร้อย กำลังกลับสู่ห้องบัญชาการทหาร...");
                try {
                    await fetch("/api/leave_room", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ room_id: currentRoomId, username: playerState.username, disband: true })
                    });
                } catch (e) {}
                switchMapRoom("command_hq");
            }
        });
    } else {
        items.push({
            title: " ถอนกำลัง / ออกจากทีมและกลับสู่ห้องบัญชาการทหาร",
            subtitle: "ออกจากทีมนี้และกลับไปยังห้องบัญชาการทหาร (Command HQ)",
            action: async () => {
                closeMenu();
                announceToPlayer("ถอนตัวออกจากทีมเรียบร้อย กำลังกลับสู่ห้องบัญชาการทหาร...");
                try {
                    await fetch("/api/leave_room", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ room_id: currentRoomId, username: playerState.username })
                    });
                } catch (e) {}
                switchMapRoom("command_hq");
            }
        });
    }

    items.push({
        title: " ปิดเมนู (ESC)",
        subtitle: "กลับสู่การควบคุมตัวละครในแผนที่จริง",
        action: () => { closeMenu(); }
    });

    const statusTitle = isCreator ? "คุณเป็นเจ้าของห้อง (กด G หรือ Enter เพื่อเริ่มรบ)" : `รอเจ้าของห้อง (${currentRoomCreator}) กดเริ่ม`;
    openAccessibleMenu(` แผนที่สมรภูมิจริง — ${statusTitle}`, items);
}
window.openWaitingMatchMenu = openWaitingMatchMenu;

function openOperationsMainMenu() {
    ensureAudioContext();
    const isHQ = (currentRoomId === "command_hq" || currentRoomId === "default" || currentTileWhere === "commander");

    if (!isHQ) {
        openWaitingMatchMenu();
        return;
    }

    const items = [
        {
            title: " สร้างทีมออกปฏิบัติการ",
            subtitle: "สร้างทีมรบใหม่ (บังคับตั้งชื่อปฏิบัติการก่อน) เลือกสังกัด และตั้งรหัสผ่าน",
            action: () => { startNewTeamCreation(); }
        },
        {
            title: " ดูรายชื่อปฏิบัติการ",
            subtitle: "ค้นหาและเข้าร่วมปฏิบัติการที่กำลังรอผู้เข้าร่วมหรือกำลังรบ",
            action: () => { openActiveTeamsMenu(); }
        },
        {
            title: ` โปรไฟล์ทหาร (รหัสเรียกขาน: ${playerState.username || "ทหาร"})`,
            subtitle: "เปลี่ยนชื่อ/รหัสเรียกขานทหาร และเลือกโหมดการควบคุม (คนตาบอด / สายตาปกติ / คอมพิวเตอร์)",
            action: () => { openProfileMenu(); }
        },
        {
            title: " คู่มือและวิธีเล่น",
            subtitle: "เปิดคู่มือการเล่น ปุ่มควบคุมทุกโหมด และโหมดผู้ชม",
            action: () => { closeMenu(true); openFirstTimeSetupModal({ expandGuide: true }); }
        },
        {
            title: " กลับสู่ชุมชน Games4All",
            subtitle: "ออกจากหน้านี้และกลับไปยังหน้าชุมชน Games4All",
            action: () => { window.location.href = window.COMMUNITY_URL || "https://tabgroup.tab.or.th/games4all/"; }
        },
        {
            title: " ปิดเมนู (ESC)",
            subtitle: "กลับสู่การควบคุมตัวละครในห้องบัญชาการทหาร",
            action: () => { closeMenu(); }
        }
    ];

    openAccessibleMenu(" ศูนย์ยุทธการห้องบัญชาการทหาร (กดลูกศรขึ้น/ลง แล้วกด Enter)", items);
}
window.openOperationsMainMenu = openOperationsMainMenu;

function promptOperationName(initialVal = "", reasonText = "") {
    const promptMsg = reasonText
        ? `${reasonText}\nกรุณาตั้งชื่อปฏิบัติการของคุณ (ห้ามเว้นว่าง และห้ามซ้ำกับปฏิบัติการอื่น):`
        : "กรุณาตั้งชื่อปฏิบัติการของคุณก่อนสร้างห้อง (ห้ามเว้นว่าง และห้ามซ้ำกับปฏิบัติการอื่น):";
    const raw = prompt(promptMsg, initialVal || "");
    if (raw === null) return null;
    return raw.trim().slice(0, 40);
}

function startNewTeamCreation() {
    // บังคับตั้งชื่อปฏิบัติการใหม่ทุกครั้ง ไม่มีการกรอกชื่ออัตโนมัติให้ เพื่อป้องกันชื่อห้องซ้ำกับผู้เล่นอื่น
    newTeamConfig.name = "";
    newTeamConfig.hasPassword = false;
    newTeamConfig.password = "";
    const entered = promptOperationName("");
    if (!entered) {
        playSFXPanned("error_beep.ogg", 0, 0.85);
        announceToPlayer("จำเป็นต้องตั้งชื่อปฏิบัติการก่อนจึงจะสร้างห้องได้ กรุณาลองใหม่อีกครั้ง");
        openOperationsMainMenu();
        return;
    }
    newTeamConfig.name = entered;
    playSFXPanned("online.ogg", 0, 0.7);
    announceToPlayer(`ตั้งชื่อปฏิบัติการเป็น: ${newTeamConfig.name} แล้ว เลือกฝ่ายหรือกดยืนยันสร้างทีมได้เลย`);
    openCreateTeamMenu();
}

function openCreateTeamMenu() {
    if (!newTeamConfig.name || !newTeamConfig.name.trim()) {
        startNewTeamCreation();
        return;
    }
    const sideLabel = newTeamConfig.teamSide === "alpha" ? " ทหาร (หน่วยรบพิเศษ)" : " ผู้ก่อการร้าย";
    const pwdLabel = newTeamConfig.hasPassword ? ` มีรหัสผ่าน (${newTeamConfig.password})` : " สาธารณะ (ไม่มีรหัสผ่าน)";

    const items = [
        {
            title: ` ชื่อปฏิบัติการ: [${newTeamConfig.name}]`,
            subtitle: "กด Enter เพื่อเปลี่ยนชื่อปฏิบัติการของคุณ",
            action: () => {
                const custom = promptOperationName(newTeamConfig.name);
                if (custom) {
                    newTeamConfig.name = custom;
                    announceToPlayer(`เปลี่ยนชื่อปฏิบัติการเป็น: ${newTeamConfig.name}`);
                } else if (custom === "") {
                    playSFXPanned("error_beep.ogg", 0, 0.8);
                    announceToPlayer("ชื่อปฏิบัติการห้ามเว้นว่าง คงชื่อเดิมไว้");
                }
                openCreateTeamMenu();
            }
        },
        {
            title: ` ฝ่ายที่ต้องการสังกัด: [${sideLabel}]`,
            subtitle: "กด Enter เพื่อสลับฝ่ายระหว่าง ทหาร (หน่วยรบพิเศษ) กับ ผู้ก่อการร้าย",
            action: () => {
                newTeamConfig.teamSide = (newTeamConfig.teamSide === "alpha" ? "bravo" : "alpha");
                playSFXPanned("online.ogg", 0, 0.7);
                announceToPlayer(`สลับสังกัดเป็น ${newTeamConfig.teamSide === "alpha" ? "ฝ่ายทหาร (หน่วยรบพิเศษ)" : "ฝ่ายผู้ก่อการร้าย"}`);
                openCreateTeamMenu();
            }
        },
        {
            title: ` การป้องกันรหัสผ่าน: [${pwdLabel}]`,
            subtitle: "กด Enter เพื่อสลับเป็นสาธารณะ หรือตั้งรหัสผ่านป้องกันห้อง",
            action: () => {
                if (!newTeamConfig.hasPassword) {
                    const pwd = prompt("กรุณาระบุรหัสผ่านห้อง (หากไม่ต้องการให้เว้นว่างไว้):", "");
                    if (pwd && pwd.trim()) {
                        newTeamConfig.hasPassword = true;
                        newTeamConfig.password = pwd.trim();
                        announceToPlayer(`ตั้งรหัสผ่านเป็น ${newTeamConfig.password} เรียบร้อย`);
                    } else {
                        newTeamConfig.hasPassword = false;
                        newTeamConfig.password = "";
                        announceToPlayer("ตั้งเป็นห้องสาธารณะ");
                    }
                } else {
                    newTeamConfig.hasPassword = false;
                    newTeamConfig.password = "";
                    announceToPlayer("ยกเลิกรหัสผ่าน ตั้งเป็นห้องสาธารณะ");
                }
                openCreateTeamMenu();
            }
        },
        {
            title: " ยืนยันสร้างปฏิบัติการ (กด Enter)",
            subtitle: `เริ่มเปิดปฏิบัติการ "${newTeamConfig.name}" ในสังกัด ${sideLabel} ทันที`,
            action: () => { executeCreateTeam(); }
        },
        {
            title: " ย้อนกลับสู่เมนูหลัก",
            subtitle: "กลับสู่เมนูศูนย์บัญชาการ",
            action: () => {
                newTeamConfig.name = "";
                openOperationsMainMenu();
            }
        }
    ];

    openAccessibleMenu(` สร้างปฏิบัติการ: ${newTeamConfig.name} (กดลูกศรขึ้น/ลง เพื่อตั้งค่า)`, items);
}

function openChooseTeamNameMenu() {
    const custom = promptOperationName(newTeamConfig.name || "");
    if (custom) {
        newTeamConfig.name = custom;
        announceToPlayer(`ตั้งชื่อปฏิบัติการเป็น: ${newTeamConfig.name}`);
        openCreateTeamMenu();
    } else {
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer("จำเป็นต้องตั้งชื่อปฏิบัติการก่อนสร้างห้อง");
        openOperationsMainMenu();
    }
}

async function executeCreateTeam() {
    const cleanOpName = (newTeamConfig.name || "").trim().slice(0, 40);
    if (!cleanOpName) {
        playSFXPanned("error_beep.ogg", 0, 0.85);
        announceToPlayer("กรุณาตั้งชื่อปฏิบัติการก่อนยืนยันสร้างห้อง");
        startNewTeamCreation();
        return;
    }
    announceToPlayer(`กำลังสร้างปฏิบัติการ "${cleanOpName}"...`);
    try {
        const resp = await fetch("/api/create_room", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                name: cleanOpName,
                team: newTeamConfig.teamSide,
                password: newTeamConfig.hasPassword ? newTeamConfig.password : "",
                creator: getCurrentUsername() || "ผู้สร้าง"
            })
        });
        const data = await resp.json();
        if (data.status === "success") {
            playSFXPanned("online.ogg", 0, 1.0);
            announceToPlayer(`สร้างปฏิบัติการ ${cleanOpName} สำเร็จ! กำลังนำคุณเข้าสู่สมรภูมิจริง...`);
            // ล้างค่าชื่อเดิมเพื่อบังคับตั้งชื่อใหม่ในครั้งถัดไป
            newTeamConfig.name = "";
            newTeamConfig.hasPassword = false;
            newTeamConfig.password = "";
            closeMenu();
            switchMapRoom(data.room_id);
        } else {
            playSFXPanned("error_beep.ogg", 0, 0.9);
            const errMsg = data.msg || "ไม่สามารถสร้างปฏิบัติการได้";
            announceToPlayer(errMsg);
            if (data.duplicate_name || resp.status === 409) {
                const retryName = promptOperationName("", errMsg);
                if (retryName) {
                    newTeamConfig.name = retryName;
                    openCreateTeamMenu();
                } else {
                    newTeamConfig.name = "";
                    openOperationsMainMenu();
                }
            } else {
                alert(errMsg);
                openCreateTeamMenu();
            }
        }
    } catch (e) {
        playSFXPanned("error_beep.ogg", 0, 0.85);
        announceToPlayer("เกิดข้อผิดพลาดในการเชื่อมต่อ กรุณาลองใหม่อีกครั้ง");
        openCreateTeamMenu();
    }
}

async function openActiveTeamsMenu() {
    announceToPlayer("กำลังโหลดรายชื่อทีมออกปฏิบัติการทั้งหมด...");
    try {
        const resp = await fetch("/api/rooms");
        const data = await resp.json();
        const rooms = (data.rooms || []).filter(r => r.id !== "command_hq" && r.id !== "default");

        if (rooms.length === 0) {
            const emptyItems = [
                {
                    title: " ยังไม่มีทีมออกปฏิบัติการในขณะนี้",
                    subtitle: "กด Enter เพื่อเลือก 'สร้างทีมออกปฏิบัติการ' เพื่อเป็นผู้นำทีมแรก",
                    action: () => { startNewTeamCreation(); }
                },
                {
                    title: " รีเฟรชค้นหาทีมอีกครั้ง",
                    subtitle: "ตรวจสอบว่ามีทีมใหม่เปิดขึ้นมาหรือไม่",
                    action: () => { openActiveTeamsMenu(); }
                },
                {
                    title: " ย้อนกลับสู่เมนูหลัก",
                    subtitle: "กลับสู่เมนูศูนย์บัญชาการ",
                    action: () => { openOperationsMainMenu(); }
                }
            ];
            openAccessibleMenu(" รายชื่อทีมออกปฏิบัติการ (ยังไม่มีทีม)", emptyItems);
            return;
        }

        const myUser = (playerState && playerState.username) || getCurrentUsername();
        const items = rooms.map(r => {
            const isPlaying = r.status === "playing";
            const isMyRoomFighter = Array.isArray(r.fighters) && myUser && r.fighters.includes(myUser);
            const statusLabel = isPlaying
                ? (isMyRoomFighter ? "กำลังปฏิบัติการ — เชื่อมต่อกลับได้" : "กำลังปฏิบัติการ — เข้าได้เฉพาะผู้ชม")
                : "กำลังรอผู้เข้าร่วม";
            const teamTitle = `${r.name} , สถานะ: ${statusLabel} : สมาชิก ทหาร ${r.alpha_count}/4 ผู้ก่อการร้าย ${r.bravo_count}/4`;
            const pwdLabel = r.has_password ? " มีรหัสผ่าน" : " สาธารณะ";
            const creatorLabel = `หัวหน้าทีม: ${r.creator || "ระบบ"}`;
            const hintLabel = isPlaying
                ? (isMyRoomFighter ? "(กด Enter เพื่อกลับเข้าสู่การรบ หรือเข้าเป็นผู้ชม)" : "(เริ่มปฏิบัติการแล้ว — กด Enter เพื่อเข้าเป็นผู้ชมเท่านั้น)")
                : "(กด Enter เพื่อเลือกฝ่ายเข้าร่วม)";
            return {
                title: teamTitle,
                subtitle: `${pwdLabel} | ${creatorLabel} ${hintLabel}`,
                action: () => { openJoinTeamOptions(r); }
            };
        });

        items.push({
            title: " รีเฟรชรายชื่อทีม",
            subtitle: "อัปเดตข้อมูลสถานะสมาชิกล่าสุด",
            action: () => { openActiveTeamsMenu(); }
        });
        items.push({
            title: " ย้อนกลับสู่เมนูหลัก",
            subtitle: "กลับสู่เมนูศูนย์บัญชาการ",
            action: () => { openOperationsMainMenu(); }
        });

        openAccessibleMenu(` รายชื่อทีมออกปฏิบัติการทั้งหมด (${rooms.length} ทีม — กดลูกศรขึ้น/ลง เพื่อเลือกทีม)`, items);
    } catch (err) {
        announceToPlayer("ไม่สามารถเชื่อมต่อรายชื่อทีมได้ กรุณาลองใหม่อีกครั้ง");
    }
}

function openJoinTeamOptions(room) {
    const isPlaying = room.status === "playing";
    const myUser = (playerState && playerState.username) || getCurrentUsername();
    const isMyRoomFighter = Array.isArray(room.fighters) && myUser && room.fighters.includes(myUser);
    const statusLabel = isPlaying ? "กำลังปฏิบัติการ" : "กำลังรอผู้เข้าร่วม";
    const titleText = `${room.name} (${statusLabel})`;

    const items = [];
    if (isPlaying && !isMyRoomFighter) {
        // ปฏิบัติการเริ่มแล้ว: ผู้เล่นอื่นเข้าได้เฉพาะโหมดผู้ชมเท่านั้น
        items.push({
            title: " 👁️ เข้ารับชมการต่อสู้ (โหมดผู้ชม Spectator)",
            subtitle: "ปฏิบัติการนี้เริ่มการรบแล้ว สามารถเข้าสังเกตการณ์และฟังเสียงพากย์สดได้เฉพาะโหมดผู้ชมเท่านั้น",
            action: () => { executeJoinTeam(room, "spectator", true); }
        });
    } else if (isPlaying && isMyRoomFighter) {
        // นักรบเดิมที่หลุดออกไปแล้วกำลังเชื่อมต่อกลับ
        items.push({
            title: " 🔄 กลับเข้าสู่การรบ (เชื่อมต่อตัวละครเดิมต่อ)",
            subtitle: "กลับเข้าควบคุมตัวละครเดิมของคุณในปฏิบัติการนี้ทันที",
            action: () => { executeJoinTeam(room, "", false); }
        });
        items.push({
            title: " 👁️ เข้ารับชมการต่อสู้ (ผู้ชม Spectator)",
            subtitle: "เข้าสังเกตการณ์การสู้รบของทั้งสองฝ่าย โดยไม่ลงเล่น",
            action: () => { executeJoinTeam(room, "spectator", true); }
        });
    } else {
        items.push({
            title: ` เข้าร่วมฝ่ายทหาร (หน่วยรบพิเศษ) [สมาชิก ${room.alpha_count}/4]`,
            subtitle: "เข้าร่วมสังกัดหน่วยรบพิเศษทหารเพื่อออกรบ",
            action: () => { executeJoinTeam(room, "alpha", false); }
        });
        items.push({
            title: ` เข้าร่วมฝ่ายผู้ก่อการร้าย [สมาชิก ${room.bravo_count}/4]`,
            subtitle: "เข้าร่วมสังกัดกองกำลังผู้ก่อการร้ายเพื่อออกรบ",
            action: () => { executeJoinTeam(room, "bravo", false); }
        });
        items.push({
            title: " 👁️ เข้ารับชมการต่อสู้ (ผู้ชม Spectator)",
            subtitle: "เข้าสังเกตการณ์การสู้รบของทั้งสองฝ่าย โดยไม่ลงเล่น",
            action: () => { executeJoinTeam(room, "spectator", true); }
        });
    }
    items.push({
        title: " ย้อนกลับไปรายชื่อปฏิบัติการ",
        subtitle: "กลับสู่หน้ารายชื่อปฏิบัติการทั้งหมด",
        action: () => { openActiveTeamsMenu(); }
    });

    openAccessibleMenu(
        isPlaying && !isMyRoomFighter
            ? ` "${titleText}" — เริ่มปฏิบัติการแล้ว (เข้าได้เฉพาะผู้ชม)`
            : ` เลือกฝ่ายในทีม "${titleText}"`,
        items
    );
}

async function executeJoinTeam(room, teamSide, isSpectator) {
    let password = "";
    if (room.has_password) {
        const inputPwd = prompt(`ทีม "${room.name}" มีรหัสผ่าน กรุณาระบุรหัสผ่าน:`, "");
        if (inputPwd === null) return;
        password = inputPwd.trim();
    }

    announceToPlayer(`กำลังเข้าร่วมทีม ${room.name}...`);
    try {
        const resp = await fetch("/api/join_room", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                room_id: room.id,
                password: password,
                username: playerState.username || "ผู้เล่น",
                team: teamSide,
                role: isSpectator ? "spectator" : "player"
            })
        });
        const data = await resp.json();
        if (data.status === "success") {
            playSFXPanned("online.ogg", 0, 1.0);
            announceToPlayer(`เข้าร่วมทีม ${room.name} สำเร็จ! กำลังนำคุณเข้าสู่สมรภูมิจริง...`);
            closeMenu();
            switchMapRoom(room.id);
        } else {
            announceToPlayer(data.msg || "ไม่สามารถเข้าร่วมทีมได้");
            alert(data.msg || "ไม่สามารถเข้าร่วมทีมได้");
        }
    } catch (e) {
        announceToPlayer("เกิดข้อผิดพลาดในการเชื่อมต่อ กรุณาลองใหม่อีกครั้ง");
    }
}

function openProfileMenu() {
    const curName = playerState.username || localStorage.getItem("pk_soldier_name") || "ทหาร";
    const curMode = currentUIMode || localStorage.getItem("pk_ui_mode") || "desktop";
    let modeLabel = "คอมพิวเตอร์ (Desktop)";
    if (curMode === "blind_mobile") modeLabel = "สัมผัสคนตาบอด (Blind Mobile)";
    else if (curMode === "sighted_mobile") modeLabel = "สัมผัสคนสายตาปกติ (Sighted Mobile)";

    const items = [
        {
            title: ` เปลี่ยนรหัสเรียกขาน (ชื่อทหาร) [ปัจจุบัน: ${curName}]`,
            subtitle: "กด Enter เพื่อเปลี่ยนชื่อรหัสเรียกขานของคุณ",
            action: () => {
                const newName = prompt("กรุณาระบุรหัสเรียกขานทหารใหม่ของคุณ:", curName);
                if (newName && newName.trim()) {
                    const oldName = getCurrentUsername();
                    const cleanName = newName.trim().slice(0, 24);
                    try {
                        localStorage.setItem("pk_soldier_name", cleanName);
                        localStorage.setItem("pk_profile_configured", "1");
                    } catch (e) {}
                    playerState.username = cleanName;
                    currentUsername = cleanName;
                    window.MY_USERNAME = cleanName;
                    updateSocketQuery();
                    if (window.history && window.history.replaceState && currentRoomId !== "command_hq" && currentRoomId !== "default") {
                        window.history.replaceState({ room_id: currentRoomId }, "", `/game?room_id=${encodeURIComponent(currentRoomId)}&username=${encodeURIComponent(cleanName)}`);
                    }
                    const hudNameEl = document.getElementById("hud-player-name");
                    if (hudNameEl) hudNameEl.innerText = `ทหาร: ${cleanName}`;
                    fetch("/api/submit_identity", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ old_username: oldName, username: cleanName, ui_mode: curMode })
                    }).then(() => syncSocketRoomNow()).catch(() => {});
                    playSFXPanned("online.ogg", 0, 0.8);
                    announceToPlayer(`เปลี่ยนรหัสเรียกขานเป็น: ${cleanName} เรียบร้อยแล้ว`);
                    openProfileMenu();
                }
            }
        },
        {
            title: ` สลับเป็น: โหมดสัมผัสคนตาบอด (Blind Mobile Mode)${curMode === "blind_mobile" ? " (กำลังใช้งาน)" : ""}`,
            subtitle: "ระบบสัมผัสและปัดนิ้วสั่งการสำหรับผู้พิการทางการเห็นและ TalkBack",
            action: () => {
                setUIMode("blind_mobile", true);
                openProfileMenu();
            }
        },
        {
            title: ` สลับเป็น: โหมดสัมผัสคนสายตาปกติ (Sighted Mobile Mode)${curMode === "sighted_mobile" ? " (กำลังใช้งาน)" : ""}`,
            subtitle: "ปุ่มสัมผัสเสมือนบนหน้าจอสำหรับโทรศัพท์และแท็บเล็ต",
            action: () => {
                setUIMode("sighted_mobile", true);
                openProfileMenu();
            }
        },
        {
            title: ` สลับเป็น: โหมดคอมพิวเตอร์คีย์บอร์ด (Desktop Mode)${curMode === "desktop" ? " (กำลังใช้งาน)" : ""}`,
            subtitle: "ควบคุมเต็มรูปแบบด้วยแป้นพิมพ์คอมพิวเตอร์และกราฟิก 3 มิติ",
            action: () => {
                setUIMode("desktop", true);
                openProfileMenu();
            }
        },
        {
            title: " ย้อนกลับสู่เมนูหลัก",
            subtitle: "กลับสู่เมนูศูนย์บัญชาการ",
            action: () => { openOperationsMainMenu(); }
        }
    ];

    openAccessibleMenu(` โปรไฟล์ทหาร — รหัสเรียกขาน: ${curName} | โหมด: ${modeLabel}`, items);
}

function openQuickTacticalMenu() {
    openOperationsMainMenu();
}

function sendTeamQuickOrder(orderType, targetUsername = "") {
    closeMenu(true);
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    playSFXPanned("radiochannel.ogg", 0, 0.75);
    socket.emit("team_quick_order", {
        room_id: currentRoomId,
        username: getCurrentUsername(),
        order: orderType,
        target_username: targetUsername || ""
    });
}
window.sendTeamQuickOrder = sendTeamQuickOrder;

function openFocusTargetSubMenu() {
    const myTeam = playerState && playerState.team;
    const enemyTeam = myTeam === "alpha" ? "bravo" : "alpha";
    const aliveEnemies = (otherPlayers || []).filter(p =>
        p && !p.is_spectator && p.team === enemyTeam && p.alive !== false && (p.hp === undefined || p.hp > 0)
    );
    if (aliveEnemies.length === 0) {
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer("ไม่พบเป้าหมายฝ่ายตรงข้ามที่ยังมีชีวิตอยู่ในขณะนี้");
        return;
    }
    aliveEnemies.sort((a, b) => {
        const da = Math.abs((a.x || 0) - (playerState.x || 0)) + Math.abs((a.y || 0) - (playerState.y || 0));
        const db = Math.abs((b.x || 0) - (playerState.x || 0)) + Math.abs((b.y || 0) - (playerState.y || 0));
        return da - db;
    });
    const items = aliveEnemies.map((e, idx) => {
        const dist = Math.abs((e.x || 0) - (playerState.x || 0)) + Math.abs((e.y || 0) - (playerState.y || 0));
        const roleTag = e.is_bot ? "บอท" : (e.bot_takeover ? "ผู้เล่น/บอทแทน" : "ผู้เล่นจริง");
        return {
            hotkey: String(idx + 1),
            title: `โจมตีเป้าหมาย: ${e.username} (${roleTag})`,
            subtitle: `ห่างประมาณ ${dist} ก้าว (Lv.${e.level || 1}) — สั่งบอททั้งทีมและแจ้งเพื่อนเข้าโจมตีเป้าหมายนี้`,
            action: () => sendTeamQuickOrder("focus_target", e.username)
        };
    });
    items.push({
        hotkey: "0",
        title: "กลับไปเมนูคำสั่งด่วน",
        subtitle: "ย้อนกลับหน้าคำสั่งยุทธวิธี",
        action: () => openQuickTacticalOrderMenu()
    });
    openAccessibleMenu("เลือกเป้าหมายฝ่ายตรงข้าม", items);
}
window.openFocusTargetSubMenu = openFocusTargetSubMenu;

function openQuickTacticalOrderMenu() {
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    const myTeam = (playerState && playerState.team) || "alpha";
    const curOrder = (currentTeamOrders && currentTeamOrders[myTeam]) || { order: "normal", label: "สถานการณ์ปกติ" };
    const items = [
        {
            hotkey: "1",
            title: "สถานการณ์ปกติ",
            subtitle: "ยกเลิกคำสั่งพิเศษ บอทปฏิบัติตามสัญชาตญาณและบทบาทเดิม",
            action: () => sendTeamQuickOrder("normal")
        },
        {
            hotkey: "2",
            title: "เข้าช่วยเพื่อน",
            subtitle: "บอทเร่งวิ่งไปชุบชีวิตเพื่อนที่ล้ม หรือเข้าช่วยเพื่อนที่กำลังปะทะและบาดเจ็บใกล้ที่สุด",
            action: () => sendTeamQuickOrder("rescue")
        },
        {
            hotkey: "3",
            title: "เข้าโจมตีแบบเลือกเป้าหมาย",
            subtitle: "เลือกฝ่ายตรงข้ามที่ต้องการให้บอททั้งทีมตีโอบและรุมโจมตีพร้อมกัน",
            action: () => openFocusTargetSubMenu()
        },
        {
            hotkey: "4",
            title: "หลบหนีเอาชีวิตรอด",
            subtitle: "บอทกระจายตัววิ่งไปคนละมุมรอบนอกแผนที่ หลบกำบังและเติมเลือดเพื่อเอาชีวิตรอด",
            action: () => sendTeamQuickOrder("evade")
        },
        {
            hotkey: "5",
            title: "รวมพลตามฉันมา",
            subtitle: "เรียกบอทในทีมทุกคนวิ่งมารวมตัวคุ้มกันรอบพิกัดของคุณ",
            action: () => sendTeamQuickOrder("regroup")
        },
        {
            hotkey: "6",
            title: "ตั้งรับคุมพื้นที่",
            subtitle: "สั่งบอทหยุดบุก เข้าที่กำบังใกล้จุดยืนแล้วดักซุ่มเฝ้ามุมรอศัตรู",
            action: () => sendTeamQuickOrder("hold")
        }
    ];
    openAccessibleMenu(`คำสั่งด่วนยุทธวิธี — แผนปัจจุบัน: ${curOrder.label || "สถานการณ์ปกติ"}`, items);
}
window.openQuickTacticalOrderMenu = openQuickTacticalOrderMenu;

function getMyTeamLeader() {
    const myTeam = (playerState && playerState.team) || "alpha";
    if (currentTeamLeaders && currentTeamLeaders[myTeam]) {
        return currentTeamLeaders[myTeam];
    }
    return null;
}

function isCurrentPlayerTeamLeader() {
    if (!playerState || playerState.is_spectator) return false;
    const myName = String(playerState.username || getCurrentUsername() || "").trim();
    const leader = getMyTeamLeader();
    if (!leader) return false;
    return myName.toLowerCase() === String(leader).trim().toLowerCase();
}

function handleKeyBAction() {
    const isBattle = Boolean(
        currentRoomId &&
        currentRoomId !== "command_hq" &&
        currentRoomId !== "default"
    );
    const isPlayingBattle = Boolean(
        isBattle &&
        currentRoomStatus === "playing" &&
        playerState &&
        !playerState.is_spectator &&
        (playerState.team === "alpha" || playerState.team === "bravo")
    );
    if (isPlayingBattle) {
        if (!isCurrentPlayerTeamLeader()) {
            const leader = getMyTeamLeader();
            playSFXPanned("error_beep.ogg", 0, 0.85);
            announceToPlayer(
                leader
                    ? `เฉพาะหัวหน้าฝั่งของคุณ (${leader}) เท่านั้นที่สามารถสั่งการบอทด้วยปุ่ม B ได้`
                    : "เฉพาะหัวหน้าฝั่งของคุณเท่านั้นที่สามารถสั่งการบอทด้วยปุ่ม B ได้",
                false
            );
            return;
        }
        openQuickTacticalOrderMenu();
    } else if (isBattle) {
        if (!isRoomCreator && !isCurrentPlayerTeamLeader()) {
            const leader = getMyTeamLeader() || currentRoomCreator;
            playSFXPanned("error_beep.ogg", 0, 0.85);
            announceToPlayer(`เฉพาะหัวหน้าฝั่ง (${leader || "เจ้าของห้อง"}) เท่านั้นที่สามารถจัดการบอทได้`, false);
            return;
        }
        openBotAndTeamMenu();
    } else {
        openBotAndTeamMenu();
    }
}
window.handleKeyBAction = handleKeyBAction;

function openBotAndTeamMenu() {
    if (currentRoomId === "command_hq" || currentRoomId === "default") {
        announceToPlayer("คุณอยู่ในห้องบัญชาการทหาร กำลังเปิดเมนูสร้างหรือดูรายชื่อปฏิบัติการให้ครับ", false);
        openOperationsMainMenu();
        return;
    }
    const myTeamName = playerState.team === "bravo" ? "ผู้ก่อการร้าย (สัญลักษณ์ สีดำ)" : "หน่วยรบพิเศษ (สัญลักษณ์ สีเขียว)";
    const items = [
        {
            title: " เติมบอทอัตโนมัติให้ครบทั้ง 2 ฝ่าย (4v4 เต็มสูบ)",
            subtitle: `เติมบอทจนครบหน่วยรบพิเศษ 4 นาย และผู้ก่อการร้าย 4 นาย แล้วเริ่มรอบใหม่ทันที`,
            action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "autofill_4v4" }); }
        },
        {
            title: ` เพิ่มบอทเข้า หน่วยรบพิเศษ (+1 นาย) [ปัจจุบัน ${matchSummary.alpha_total}/4]`,
            subtitle: "เพิ่มทหาร AI เข้าช่วยฝั่งหน่วยรบพิเศษ",
            action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "add_bot_alpha" }); }
        },
        {
            title: ` เพิ่มบอทเข้า ผู้ก่อการร้าย (+1 นาย) [ปัจจุบัน ${matchSummary.bravo_total}/4]`,
            subtitle: "เพิ่มทหาร AI เข้าช่วยฝั่งผู้ก่อการร้าย",
            action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "add_bot_bravo" }); }
        },
        {
            title: ` สลับฝ่ายของคุณ (ปัจจุบันคุณอยู่: ${myTeamName})`,
            subtitle: "ย้ายข้างไปอีกฝ่ายและเกิดที่ฐานของฝ่ายนั้น",
            action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "switch_team" }); }
        },
        {
            title: " เริ่มรอบการรบใหม่ทันที (Restart 4v4 Round)",
            subtitle: "ชุบชีวิตทุกคนและส่งกลับจุดเกิดประจำทีมเพื่อเริ่มรอบใหม่",
            action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "restart_round" }); }
        },
        {
            title: " ลบบอททั้งหมดออกจากสมรภูมิ",
            subtitle: "นำบอท AI ออกทั้งหมด เหลือเฉพาะผู้เล่นจริง",
            action: () => { closeMenu(); socket.emit("manage_team_bots", { action: "clear_bots" }); }
        },
        {
            title: " เปิดห้องเตรียมความพร้อมทีม (Assembly)",
            subtitle: "เปิดเมนูจัดเตรียมสมาชิก สลับฝ่าย และจัดการบอทของห้องนี้",
            action: () => { openOperationAssemblyMenu(currentRoomId); }
        },
        {
            title: " กลับศูนย์บัญชาการทหาร (Command HQ)",
            subtitle: "ออกจากห้องนี้และกลับไปยังห้องบัญชาการทหารและสนามฝึกซ้อม",
            action: () => { switchMapRoom("command_hq"); }
        }
    ];
    openAccessibleMenu(` จัดการทีม 4v4 และบอท AI (อัลฟ่า ${matchSummary.alpha_total}/4 vs บราโว่ ${matchSummary.bravo_total}/4)`, items);
}

function openArmoryMenu() {
    const items = [
        {
            title: " เติมกระสุนทุกสล็อตเต็มอัตราศึก + ฟื้นฟู HP เต็ม",
            subtitle: "รีเซ็ตกระสุนสำรอง 6 แม็กกาซีนทุกกระบอก",
            action: () => { closeMenu(); socket.emit("resupply_all"); }
        }
    ];

    armoryCatalog.forEach(w => {
        const wLvl = w.lvl || 1;
        const pLvl = playerState.level || 1;
        const unlocked = pLvl >= wLvl;
        const statusTxt = unlocked ? ` พร้อมใช้ (Lv.${wLvl})` : ` ต้องใช้ Lv.${wLvl}`;
        const modeTxt = w.mode === "auto" ? "ยิงรัว Auto" : (w.requires_ammo ? "ยิงทีละนัด" : "ประชิด");
        const ammoTxt = w.requires_ammo ? `จุ ${w.max_ammo} นัด (${w.bullet_thai})` : "ไม่ใช้กระสุน";
        items.push({
            title: `[Lv.${wLvl}] ติดตั้ง ${w.thai_name} ลงในสล็อต ${playerState.current_slot} (${statusTxt})`,
            subtitle: `พลังโจมตี (ATK) ${w.atk || w.max_dmg} | ระยะ ${w.range} ก้าว | ${modeTxt} | ${ammoTxt}`,
            action: () => {
                closeMenu();
                socket.emit("equip_armory_weapon", {
                    slot: playerState.current_slot,
                    weapon_id: w.id
                });
            }
        });
    });

    openAccessibleMenu(` คลังแสงยุทธโธปกรณ์ (เลเวลของคุณ: Lv.${playerState.level || 1} | เลือกใส่สล็อต ${playerState.current_slot})`, items);
}

async function openOnlinePlayersMenu() {
    announceToPlayer("กำลังโหลดรายชื่อผู้เล่นออนไลน์ทั้งหมดในระบบ...");
    const items = [];
    let totalOnline = 1;

    try {
        const resp = await fetch(getAppUrl(
            "/api/online_players?room_id=" + encodeURIComponent(currentRoomId || "command_hq") +
            "&username=" + encodeURIComponent(getCurrentUsername() || "")
        ));
        const data = await resp.json();
        const globalPlayers = (data && data.status === "success" && Array.isArray(data.players)) ? data.players : [];
        totalOnline = globalPlayers.length || 1;

        globalPlayers.forEach(p => {
            const roomTag = p.same_room
                ? `ห้องปัจจุบัน (${p.room_name})`
                : `ห้อง: ${p.room_name} (${p.room_status_label})`;

            if (p.is_self) {
                const myStatus = playerState.alive === false ? "บาดเจ็บรอชุบ" : `HP ${playerState.hp}/${playerState.max_hp}`;
                items.push({
                    title: `ตัวคุณ: ${p.username} (${p.team_name}) — ${roomTag}`,
                    subtitle: `พิกัด (${playerState.x}, ${playerState.y}) | ${myStatus} | Lv.${p.level} | อาวุธ: ${getCurrentWeapon()?.thai_name || "-"}`,
                    action: () => { closeMenu(); checkCoordinates(); }
                });
                return;
            }

            const takeoverTag = p.bot_takeover ? " [บอท AI ควบคุมแทนชั่วคราว]" : "";
            if (p.same_room && !p.is_spectator) {
                const dist = Math.round(Math.hypot((p.x || 0) - playerState.x, (p.y || 0) - playerState.y));
                const sameTeam = p.team === playerState.team;
                const hpTxt = p.alive
                    ? `HP ${p.hp}/${p.max_hp}`
                    : (sameTeam ? "นอนหมดสติ! (เดินไปที่พิกัดนี้แล้วกด Enter เพื่อชุบชีวิต)" : "เสียชีวิตแล้ว");
                items.push({
                    title: `${p.username} (${p.team_name})${takeoverTag} — ${roomTag} | ห่าง ${dist} ก้าว`,
                    subtitle: `พิกัด (${p.x}, ${p.y}) | ${hpTxt} | Lv.${p.level} | อาวุธ: ${p.weapon_name || "-"}`,
                    action: () => {
                        closeMenu();
                        announceToPlayer(`${p.username} (${p.team_name})${takeoverTag} อยู่ในห้องเดียวกัน พิกัด ${p.x}, ${p.y} ห่าง ${dist} ก้าว สถานะ: ${hpTxt}`);
                    }
                });
            } else {
                const stateTxt = p.is_spectator
                    ? "กำลังรับชมการต่อสู้"
                    : (p.bot_takeover ? "ขาดการติดต่อ (บอท AI ควบคุมแทน)" : (p.alive ? `ออนไลน์ (Lv.${p.level})` : `หมดสติ (Lv.${p.level})`));
                items.push({
                    title: `${p.username} (${p.team_name})${takeoverTag} — ${roomTag}`,
                    subtitle: `สถานะ: ${stateTxt}`,
                    action: () => {
                        closeMenu();
                        announceToPlayer(`${p.username} (${p.team_name}) อยู่ที่ ${roomTag} สถานะ: ${stateTxt}`);
                    }
                });
            }
        });
    } catch (e) {
        // Fallback กรณีเครือข่ายช้า แสดงผู้เล่นในห้องปัจจุบันก่อน
        items.push({
            title: `ตัวคุณ: ${playerState.username} (${playerState.team_name || "ทีมอัลฟ่า"}) — พิกัด (${playerState.x}, ${playerState.y})`,
            subtitle: `HP ${playerState.hp}/${playerState.max_hp}`,
            action: () => { closeMenu(); checkCoordinates(); }
        });
    }

    // แสดงบอท AI ที่ร่วมรบอยู่ในห้องปัจจุบันไว้ด้านล่าง (เฉพาะในสมรภูมิจริง)
    const roomBots = (otherPlayers || []).filter(p => p.is_bot);
    if (roomBots.length > 0) {
        roomBots.forEach(b => {
            const dist = Math.round(Math.hypot(b.x - playerState.x, b.y - playerState.y));
            const sameTeam = b.team === playerState.team;
            const teamName = b.team === "bravo" ? "ผู้ก่อการร้าย" : "หน่วยรบพิเศษ";
            const statusTxt = b.alive ? `HP ${b.hp}/${b.max_hp}` : (sameTeam ? "นอนหมดสติ (ชุบได้)" : "เสียชีวิตแล้ว");
            items.push({
                title: `[บอท AI] ${b.username} (${teamName}) — พิกัด (${b.x}, ${b.y}) ห่าง ${dist} ก้าว`,
                subtitle: `${statusTxt} | อาวุธ: ${b.weapon_name || "-"}`,
                action: () => {
                    closeMenu();
                    announceToPlayer(`บอท ${b.username} (${teamName}) พิกัด ${b.x}, ${b.y} ห่าง ${dist} ก้าว ${statusTxt}`);
                }
            });
        });
    }

    const battleSummary = isBattleRoom()
        ? ` | ห้องนี้ อัลฟ่า ${matchSummary.alpha_alive}/${matchSummary.alpha_total} vs บราโว่ ${matchSummary.bravo_alive}/${matchSummary.bravo_total}`
        : "";
    openAccessibleMenu(
        `ผู้เล่นออนไลน์ทั้งหมดในระบบขณะนี้ (${totalOnline} นาย${battleSummary} — กดลูกศรขึ้น/ลงเพื่อดูทุกคน)`,
        items
    );
}

async function openOperationAssemblyMenu(roomId, isSilentUpdate = false) {
    if (!roomId) return;
    window.currentAssemblyRoomId = roomId;

    const myName = (playerState && playerState.username) || window.MY_USERNAME || (typeof localStorage !== "undefined" && localStorage.getItem("pk_soldier_name")) || "ทหาร";

    // Join socket assembly room to receive live events
    if (typeof socket !== "undefined" && socket.connected) {
        socket.emit("join_assembly_room", {
            room_id: roomId,
            username: myName
        });
    }

    if (!isSilentUpdate) {
        announceToPlayer("กำลังโหลดข้อมูลห้องเตรียมความพร้อมทีม...");
    }

    try {
        const resp = await fetch(`/api/lobby_state?room_id=${encodeURIComponent(roomId)}&username=${encodeURIComponent(myName)}`);
        const data = await resp.json();
        if (data.status !== "success") {
            announceToPlayer(data.msg || "ไม่พบทีมออกปฏิบัติการนี้ หรือทีมถูกปิดไปแล้ว");
            window.currentAssemblyRoomId = null;
            openActiveTeamsMenu();
            return;
        }

        const roomName = data.room_name || "ทีมปฏิบัติการ";
        const isCreator = Boolean(data.is_creator);
        const alphaMembers = data.alpha_members || [];
        const bravoMembers = data.bravo_members || [];

        // Check which side I am on
        let myTeam = "alpha";
        if (bravoMembers.some(m => m.username === myName)) {
            myTeam = "bravo";
        }
        const myTeamName = myTeam === "alpha" ? "หน่วยรบพิเศษ (ทหาร)" : "ผู้ก่อการร้าย";
        const otherTeam = myTeam === "alpha" ? "bravo" : "alpha";
        const otherTeamName = otherTeam === "alpha" ? "หน่วยรบพิเศษ (ทหาร)" : "ผู้ก่อการร้าย";

        const items = [];

        // 1. Host controls
        if (isCreator) {
            items.push({
                title: " [เจ้าของห้อง] เริ่มออกปฏิบัติการทันที (Enter)",
                subtitle: "กด Enter เพื่อพาสมาชิกทุกคนและบอทเข้าสู่สมรภูมิรบพร้อมกันทันที (ระบบจะเติมบอท 4v4 ให้อัตโนมัติหากยังไม่เต็ม)",
                action: async () => {
                    announceToPlayer("กำลังเริ่มออกปฏิบัติการ ทุกคนกำลังเข้าสู่สมรภูมิพร้อมกัน...");
                    try {
                        const startResp = await fetch("/api/start_match", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                room_id: roomId,
                                username: myName,
                                autofill_4v4: true
                            })
                        });
                        const startData = await startResp.json();
                        if (startData.status === "success") {
                            if (startData.match_payload) {
                                applyMatchStartedPayload(startData.match_payload);
                            }
                        } else {
                            announceToPlayer(startData.msg || "ไม่สามารถเริ่มเกมได้");
                            alert(startData.msg || "ไม่สามารถเริ่มเกมได้");
                        }
                    } catch (err) {
                        announceToPlayer("เกิดข้อผิดพลาดในการเริ่มออกปฏิบัติการ");
                    }
                }
            });

            items.push({
                title: " [เจ้าของห้อง] เติมบอทให้เต็มทั้งสองฝ่าย (4v4)",
                subtitle: `ปัจจุบัน รบพิเศษ ${alphaMembers.length}/4 vs ก่อการร้าย ${bravoMembers.length}/4 — กด Enter เพื่อเติมบอทให้เต็มฝ่ายละ 4 นายทันที`,
                action: async () => {
                    announceToPlayer("กำลังเติมบอททั้งสองฝ่ายให้เต็ม 4v4...");
                    try {
                        await fetch("/api/lobby_action", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                room_id: roomId,
                                action: "autofill_4v4",
                                username: myName
                            })
                        });
                        openOperationAssemblyMenu(roomId, true);
                    } catch (e) {}
                }
            });

            items.push({
                title: " [เจ้าของห้อง] ลบบอททั้งหมดออกจากห้อง",
                subtitle: "ลบบอททั้งหมดออกจากทั้งฝ่ายทหารและฝ่ายผู้ก่อการร้าย เหลือไว้เฉพาะผู้เล่นคนจริง",
                action: async () => {
                    announceToPlayer("กำลังลบบอททั้งหมดออกจากห้อง...");
                    try {
                        await fetch("/api/lobby_action", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                room_id: roomId,
                                action: "clear_bots",
                                username: myName
                            })
                        });
                        openOperationAssemblyMenu(roomId, true);
                    } catch (e) {}
                }
            });
        }

        // 2. Switch team
        items.push({
            title: ` สลับฝ่าย: ย้ายไปสังกัดฝ่าย${otherTeamName}`,
            subtitle: `ปัจจุบันคุณสังกัดฝ่าย${myTeamName} — กด Enter เพื่อย้ายไปร่วมฝ่าย${otherTeamName}`,
            action: async () => {
                announceToPlayer(`กำลังย้ายไปฝ่าย${otherTeamName}...`);
                try {
                    const actResp = await fetch("/api/lobby_action", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            room_id: roomId,
                            action: "join_or_update",
                            team: otherTeam,
                            username: myName
                        })
                    });
                    const actData = await actResp.json();
                    if (actData.status === "success") {
                        playSFXPanned("online.ogg", 0, 1.0);
                        announceToPlayer(`ย้ายไปฝ่าย${otherTeamName} เรียบร้อยแล้ว`);
                        openOperationAssemblyMenu(roomId, true);
                    } else {
                        announceToPlayer(actData.msg || "ไม่สามารถสลับฝ่ายได้");
                    }
                } catch (e) {
                    announceToPlayer("เกิดข้อผิดพลาดในการสลับฝ่าย");
                }
            }
        });

        // 3. Alpha Team Roster
        const alphaNames = alphaMembers.map((m, idx) => {
            const role = m.is_creator ? " (หัวหน้าทีม)" : (m.is_bot ? " (บอท)" : " (ผู้เล่น)");
            const meTag = m.username === myName ? " [ตัวคุณ]" : "";
            return `${idx + 1}. ${m.username}${role}${meTag}`;
        });
        const alphaSub = alphaNames.length > 0 ? alphaNames.join(" | ") : "ยังไม่มีสมาชิก";
        items.push({
            title: ` ฝ่ายทหาร (หน่วยรบพิเศษ) [สมาชิก ${alphaMembers.length}/4 นาย]`,
            subtitle: `${alphaSub} (กด Enter เพื่อฟังรายชื่อทหาร)`,
            action: () => {
                announceToPlayer(`สมาชิกฝ่ายหน่วยรบพิเศษทหาร: ${alphaNames.join(", ")}`);
            }
        });

        // 4. Bravo Team Roster
        const bravoNames = bravoMembers.map((m, idx) => {
            const role = m.is_creator ? " (หัวหน้าทีม)" : (m.is_bot ? " (บอท)" : " (ผู้เล่น)");
            const meTag = m.username === myName ? " [ตัวคุณ]" : "";
            return `${idx + 1}. ${m.username}${role}${meTag}`;
        });
        const bravoSub = bravoNames.length > 0 ? bravoNames.join(" | ") : "ยังไม่มีสมาชิก";
        items.push({
            title: ` ฝ่ายผู้ก่อการร้าย [สมาชิก ${bravoMembers.length}/4 นาย]`,
            subtitle: `${bravoSub} (กด Enter เพื่อฟังรายชื่อผู้ก่อการร้าย)`,
            action: () => {
                announceToPlayer(`สมาชิกฝ่ายผู้ก่อการร้าย: ${bravoNames.join(", ")}`);
            }
        });

        // 5. Leave / Disband room
        if (isCreator) {
            items.push({
                title: " [เจ้าของห้อง] ยกเลิกทีมออกปฏิบัติการ (ยุบทีม)",
                subtitle: "ยุบทีมนี้และพาสมาชิกทุกคนกลับสู่ห้องบัญชาการทหาร",
                action: async () => {
                    const confirmLeave = confirm(`คุณเป็นหัวหน้าทีม "${roomName}" แน่ใจหรือไม่ว่าต้องการยกเลิกทีมนี้?`);
                    if (!confirmLeave) return;
                    announceToPlayer("กำลังยกเลิกทีมออกปฏิบัติการ...");
                    try {
                        await fetch("/api/leave_room", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                room_id: roomId,
                                username: myName,
                                disband: true
                            })
                        });
                    } catch (e) {}
                    if (typeof socket !== "undefined" && socket.connected) {
                        socket.emit("leave_assembly_room", { room_id: roomId, username: myName });
                    }
                    window.currentAssemblyRoomId = null;
                    closeMenu();
                    playSFXPanned("offline.ogg", 0, 1.0);
                    announceToPlayer(`ยกเลิกทีม ${roomName} เรียบร้อยแล้ว กลับสู่ห้องบัญชาการทหาร`);
                }
            });
        } else {
            items.push({
                title: " ถอนตัวออกจากทีม / กลับสู่ห้องบัญชาการทหาร",
                subtitle: "ออกจากทีมนี้เพื่อกลับสู่ห้องบัญชาการทหาร",
                action: async () => {
                    announceToPlayer("กำลังถอนตัวออกจากทีม...");
                    try {
                        await fetch("/api/leave_room", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                room_id: roomId,
                                username: myName
                            })
                        });
                    } catch (e) {}
                    if (typeof socket !== "undefined" && socket.connected) {
                        socket.emit("leave_assembly_room", { room_id: roomId, username: myName });
                    }
                    window.currentAssemblyRoomId = null;
                    closeMenu();
                    playSFXPanned("offline.ogg", 0, 1.0);
                    announceToPlayer(`ถอนตัวออกจากทีม ${roomName} แล้ว กลับสู่ห้องบัญชาการทหาร`);
                }
            });
        }

        const statusLabel = isCreator ? "คุณเป็นหัวหน้าทีม (รอคุณกดเริ่ม)" : `หัวหน้าทีม: ${data.creator || "ระบบ"} (รอหัวหน้ากดเริ่ม)`;
        const menuTitleText = ` เตรียมความพร้อมทีม: ${roomName} (${statusLabel})`;
        openAccessibleMenu(menuTitleText, items, isSilentUpdate);
    } catch (err) {
        announceToPlayer("ไม่สามารถโหลดข้อมูลห้องเตรียมความพร้อมได้");
        window.currentAssemblyRoomId = null;
    }
}
window.openOperationAssemblyMenu = openOperationAssemblyMenu;

function openAccessibleMenu(titleText, items, preserveIndex = false) {
    currentMode = "menu";
    activeMenu = items;
    if (!preserveIndex || menuIndex >= activeMenu.length) {
        menuIndex = 0;
    }
    if (menuTitle) menuTitle.innerText = titleText;
    renderMenuItems();
    if (menuContainer) menuContainer.style.display = "block";
    if (activeMenu.length > 0 && !preserveIndex) {
        announceToPlayer(`${titleText}. รายการที่ 1: ${activeMenu[0].title}`);
    }
}

function renderMenuItems() {
    if (!menuList) return;
    menuList.textContent = "";
    activeMenu.forEach((item, idx) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "menu-card" + (idx === menuIndex ? " active" : "");

        const leftDiv = document.createElement("div");
        leftDiv.className = "menu-card-left";

        const titleDiv = document.createElement("div");
        titleDiv.className = "menu-card-title";
        titleDiv.textContent = item.title || "";

        const subDiv = document.createElement("div");
        subDiv.className = "menu-card-subtitle";
        subDiv.textContent = item.subtitle || "";

        leftDiv.appendChild(titleDiv);
        leftDiv.appendChild(subDiv);
        btn.appendChild(leftDiv);

        btn.onclick = () => {
            if (typeof item.action === "function") item.action();
        };
        menuList.appendChild(btn);
    });
}

function closeMenu(silent = false) {
    currentMode = "map";
    activeMenu = [];
    if (menuContainer) menuContainer.style.display = "none";
    setTimeout(() => focusGameStage(), 20);
    if (!silent) {
        announceToPlayer("ปิดเมนู กลับสู่สมรภูมิ");
    }
}
window.closeMenu = closeMenu;

function handleMenuKeydown(e) {
    const k = e.key || "";
    const c = e.code || "";
    const kc = e.keyCode || e.which || 0;
    if (k === "Escape" || k === "Backspace" || c === "Escape" || c === "Backspace" || kc === 27 || kc === 8) {
        e.preventDefault();
        if (window.currentAssemblyRoomId) {
            const confirmLeave = confirm("คุณต้องการออกจากห้องเตรียมความพร้อมทีมนี้หรือไม่?");
            if (!confirmLeave) return;
            const rId = window.currentAssemblyRoomId;
            const myName = (playerState && playerState.username) || window.MY_USERNAME || "";
            fetch("/api/leave_room", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ room_id: rId, username: myName })
            }).catch(() => {});
            if (typeof socket !== "undefined" && socket.connected) {
                socket.emit("leave_assembly_room", { room_id: rId, username: myName });
            }
            window.currentAssemblyRoomId = null;
        }
        closeMenu();
        return;
    }
    if (k === "ArrowDown" || k === "Down" || c === "ArrowDown" || kc === 40) {
        e.preventDefault();
        if (menuIndex < activeMenu.length - 1) {
            menuIndex++;
            renderMenuItems();
            const cur = activeMenu[menuIndex];
            announceToPlayer(`${cur.title}. ${cur.subtitle || ""}`);
        }
        return;
    }
    if (k === "ArrowUp" || k === "Up" || c === "ArrowUp" || kc === 38) {
        e.preventDefault();
        if (menuIndex > 0) {
            menuIndex--;
            renderMenuItems();
            const cur = activeMenu[menuIndex];
            announceToPlayer(`${cur.title}. ${cur.subtitle || ""}`);
        }
        return;
    }
    if (k === "Enter" || k === " " || c === "Enter" || c === "NumpadEnter" || c === "Space" || kc === 13 || kc === 32) {
        e.preventDefault();
        const cur = activeMenu[menuIndex];
        if (cur && typeof cur.action === "function") {
            cur.action();
        }
        return;
    }
    // รองรับกดเลขลัด 0-9 (รวมแถวคีย์บอร์ดไทย เกษมณี) ในเมนูคำสั่งด่วนเพื่อสั่งการได้ภายในเสี้ยววินาที!
    const thaiDigitMap = { "ๅ": "1", "/": "2", "-": "3", "ภ": "4", "ถ": "5", "ุ": "6", "ึ": "7", "ค": "8", "ต": "9", "จ": "0" };
    let digitKey = "";
    if (/^Digit([0-9])$/.test(c)) {
        digitKey = c.slice(5);
    } else if (/^Numpad([0-9])$/.test(c)) {
        digitKey = c.slice(6);
    } else if (/^[0-9]$/.test(k)) {
        digitKey = k;
    } else if (thaiDigitMap[k]) {
        digitKey = thaiDigitMap[k];
    }
    if (digitKey && Array.isArray(activeMenu)) {
        const hkItem = activeMenu.find(item => item && item.hotkey === digitKey);
        if (hkItem && typeof hkItem.action === "function") {
            e.preventDefault();
            hkItem.action();
            return;
        }
    }
}

// ==========================================
//  2D VISUAL RADAR CANVAS
// ==========================================
let visualModeEnabled = true;

function toggleVisualMode() {
    visualModeEnabled = !visualModeEnabled;
    const cw = document.getElementById("canvas-wrapper");
    if (cw) cw.style.display = visualModeEnabled ? "flex" : "none";
}
window.toggleVisualMode = toggleVisualMode;

// ==========================================
//  FAIR PLAY FOG OF WAR, SOUND RADAR & 4-PLAYER SQUAD BAR
// ==========================================
let radarSoundBlips = [];
const recentShooterUntil = new Map();
let radarAnimTimer = null;

function hasClientGridLOS(x1, y1, x2, y2) {
    let cx = Math.round(x1);
    let cy = Math.round(y1);
    const tx = Math.round(x2);
    const ty = Math.round(y2);
    const dx = Math.abs(tx - cx);
    const dy = Math.abs(ty - cy);
    const sx = cx < tx ? 1 : -1;
    const sy = cy < ty ? 1 : -1;
    let err = dx - dy;
    let guard = 0;
    while (cx !== tx || cy !== ty) {
        if (++guard > 160) break;
        const e2 = 2 * err;
        if (e2 > -dy) { err -= dy; cx += sx; }
        if (e2 < dx) { err += dx; cy += sy; }
        if (cx === tx && cy === ty) break;
        const tile = mapGridLookup.get(`${cx},${cy}`);
        if (tile && (tile.where === "wall" || tile.where === "blocked" || tile.where === "solid")) {
            return false;
        }
    }
    return true;
}

function pushRadarSoundBlip(x, y, actor, kind = "shot") {
    const now = Date.now();
    radarSoundBlips.push({
        x: Number(x),
        y: Number(y),
        actor: actor || "",
        kind,
        createdAt: now,
        durationMs: kind === "downed" ? 4500 : 3600
    });
    if (radarSoundBlips.length > 24) {
        radarSoundBlips.shift();
    }
    if (actor) {
        recentShooterUntil.set(actor, now + 3600);
    }
    ensureRadarPulseLoop();
    drawRadarCanvas();
}

function isEnemyVisibleFairPlay(p) {
    if (!p || !playerState) return false;
    if (playerState.is_spectator) return true;
    if (p.team === playerState.team) return true;
    const dist = Math.hypot((p.x || 0) - (playerState.x || 0), (p.y || 0) - (playerState.y || 0));
    // 1. ระยะใกล้มาก (<= 10 ก้าว เทียบเท่าระยะได้ยินเสียงฝีเท้าชัดเจนของคนตาบอด)
    if (dist <= 10.5) return true;
    // 2. เพิ่งยิงปืนส่งเสียงดังภายใน 3.6 วินาที (เทียบเท่าการได้ยินเสียงปืน 3 มิติ)
    const exp = recentShooterUntil.get(p.username) || 0;
    if (Date.now() < exp && dist <= 45.0) return true;
    // 3. อยู่ในระยะสายตาเปิดโล่ง (ไม่มีกำแพงบัง และไม่เกิน 24 ก้าว)
    if (dist <= 24.0 && hasClientGridLOS(playerState.x, playerState.y, p.x, p.y)) {
        return true;
    }
    return false;
}
window.isEnemyVisibleFairPlay = isEnemyVisibleFairPlay;

function ensureRadarPulseLoop() {
    if (radarAnimTimer) return;
    radarAnimTimer = setInterval(() => {
        const now = Date.now();
        radarSoundBlips = radarSoundBlips.filter(b => (now - b.createdAt) < b.durationMs);
        const hasDownedAlly = (otherPlayers || []).some(p => p.team === playerState.team && !p.alive);
        if (radarSoundBlips.length === 0 && !hasDownedAlly) {
            clearInterval(radarAnimTimer);
            radarAnimTimer = null;
            return;
        }
        drawRadarCanvas();
    }, 140);
}

function computeMemberReviveSec(m) {
    if (!m || m.alive !== false) return 0;
    if (m.revive_ready) return 0;
    if (m.downed_at && m.downed_at > 0) {
        const elapsed = (Date.now() / 1000) - m.downed_at;
        return Math.max(0, Math.ceil(60 - elapsed));
    }
    return Math.max(0, Math.ceil(m.revive_wait_sec || 0));
}

function updateSquadBar() {
    const panel = document.getElementById("squad-status-panel");
    const listEl = document.getElementById("squad-members-list");
    const titleEl = document.getElementById("squad-panel-title");
    const aliveEl = document.getElementById("squad-panel-alive");
    if (!panel || !listEl) return;

    const isBattleRoom = Boolean(currentRoomId && currentRoomId !== "command_hq" && currentRoomId !== "default");
    if (!isBattleRoom || !playerState || playerState.is_spectator || !["alpha", "bravo"].includes(playerState.team)) {
        panel.style.display = "none";
        return;
    }

    const myTeam = playerState.team;
    const myEntry = {
        username: playerState.username,
        team: myTeam,
        hp: playerState.hp || 0,
        max_hp: playerState.max_hp || 1000,
        alive: playerState.alive !== false && (playerState.hp || 0) > 0,
        downed_at: playerState.downed_at || 0,
        revive_wait_sec: playerState.revive_wait_sec || 0,
        revive_ready: Boolean(playerState.revive_ready),
        online: true,
        is_bot: false,
        isSelf: true,
        x: playerState.x,
        y: playerState.y
    };

    const teammates = (otherPlayers || [])
        .filter(p => !p.is_spectator && p.team === myTeam && p.username !== playerState.username)
        .map(p => ({ ...p, isSelf: false }));

    teammates.sort((a, b) => {
        const aDown = a.alive === false ? 0 : 1;
        const bDown = b.alive === false ? 0 : 1;
        if (aDown !== bDown) return aDown - bDown;
        return (a.is_bot ? 1 : 0) - (b.is_bot ? 1 : 0);
    });

    const squad = [myEntry, ...teammates].slice(0, 4);
    const aliveCount = squad.filter(m => m.alive !== false && (m.hp || 0) > 0).length;

    if (titleEl) {
        titleEl.textContent = myTeam === "bravo" ? "ผู้ก่อการร้าย" : "หน่วยรบพิเศษ";
    }
    if (aliveEl) {
        aliveEl.textContent = `${aliveCount}/${squad.length}`;
    }

    const orderBadge = document.getElementById("team-order-badge");
    if (orderBadge) {
        const myOrder = (currentTeamOrders && currentTeamOrders[myTeam]) || null;
        if (currentRoomStatus === "playing" && myOrder && myOrder.order && myOrder.order !== "normal") {
            orderBadge.textContent = `📡 แผนทีม: ${myOrder.label || myOrder.order}`;
            orderBadge.style.display = "block";
        } else {
            orderBadge.style.display = "none";
        }
    }

    panel.style.display = "block";
    listEl.textContent = "";

    squad.forEach((m, idx) => {
        const isAlive = m.alive !== false && (m.hp || 0) > 0;
        const waitSec = computeMemberReviveSec(m);
        const isReviveReady = !isAlive && waitSec <= 0;
        const maxHp = Math.max(1, m.max_hp || 1000);
        const hpVal = Math.max(0, Math.min(maxHp, Math.round(m.hp || 0)));
        const hpPct = isAlive ? Math.round((hpVal / maxHp) * 100) : 0;

        const card = document.createElement("div");
        card.className = "squad-card";
        if (m.isSelf) card.classList.add("is-self");
        if (myTeam === "bravo") card.classList.add("is-bravo");
        if (m.online === false && !m.is_bot) card.classList.add("is-offline");
        if (!isAlive) {
            card.classList.add(isReviveReady ? "is-revive-ready" : "is-downed");
        }

        const topRow = document.createElement("div");
        topRow.className = "squad-card-top";

        const nameSpan = document.createElement("span");
        nameSpan.className = "squad-member-name";
        const suffix = m.isSelf
            ? " (คุณ)"
            : (m.is_bot ? " [บอท]" : (m.bot_takeover ? " [บอทแทน]" : (m.online === false ? " [หลุด]" : "")));
        nameSpan.textContent = `${idx + 1}. ${m.username || ""}${suffix}`;

        const hpSpan = document.createElement("span");
        hpSpan.className = "squad-member-hp-txt";
        hpSpan.textContent = isAlive ? `${hpVal}` : "หมดสติ";

        topRow.appendChild(nameSpan);
        topRow.appendChild(hpSpan);
        card.appendChild(topRow);

        const track = document.createElement("div");
        track.className = "squad-hp-track";
        const fill = document.createElement("div");
        fill.className = "squad-hp-fill" + (hpPct <= 25 ? " hp-low" : (hpPct <= 55 ? " hp-mid" : ""));
        fill.style.width = `${hpPct}%`;
        track.appendChild(fill);
        card.appendChild(track);

        if (!isAlive) {
            const revPill = document.createElement("div");
            revPill.className = "squad-revive-pill";
            const leftTxt = document.createElement("span");
            const rightTxt = document.createElement("span");
            if (isReviveReady) {
                leftTxt.textContent = "💉 พร้อมชุบ!";
                rightTxt.textContent = m.isSelf ? "รอเพื่อน" : "แตะนำทาง";
            } else {
                leftTxt.textContent = `💉 รอชุบ ${waitSec} วิ`;
                rightTxt.textContent = m.isSelf ? "หมดสติ" : "แตะนำทาง";
            }
            revPill.appendChild(leftTxt);
            revPill.appendChild(rightTxt);
            card.appendChild(revPill);

            if (!m.isSelf) {
                card.title = `แตะเพื่อปักหมุดนำทางไปชุบ ${m.username}`;
                card.addEventListener("click", (ev) => {
                    ev.stopPropagation();
                    trackedTarget = { kind: "player", id: m.username, label: m.username };
                    if (typeof checkTrackedDistance === "function") {
                        checkTrackedDistance();
                    }
                    playSFXPanned("beep.ogg", 0, 0.75);
                });
            }
        }

        listEl.appendChild(card);
    });
}
window.updateSquadBar = updateSquadBar;

setInterval(() => {
    const hasDowned = (playerState && playerState.alive === false) ||
        (otherPlayers || []).some(p => p.team === (playerState && playerState.team) && p.alive === false);
    if (hasDowned) {
        updateSquadBar();
    }
}, 1000);

let radarTerrainCanvas = null;
let radarTerrainSig = "";
const RADAR_BAKE_CELL = 14;
let radarBakeBounds = { minX: 0, minY: 0, maxX: 100, maxY: 100 };

function bakeSatelliteRadarTerrain() {
    if (!mapGridCache || mapGridCache.length === 0) return null;
    const sig = `${currentRoomId}_${mapGridCache.length}`;
    if (radarTerrainCanvas && radarTerrainSig === sig) return radarTerrainCanvas;

    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (let i = 0; i < mapGridCache.length; i++) {
        const t = mapGridCache[i];
        if (t.x < minX) minX = t.x;
        if (t.y < minY) minY = t.y;
        if (t.x > maxX) maxX = t.x;
        if (t.y > maxY) maxY = t.y;
    }
    radarBakeBounds = { minX, minY, maxX, maxY };
    const cols = Math.max(1, maxX - minX + 1);
    const rows = Math.max(1, maxY - minY + 1);
    const cell = RADAR_BAKE_CELL;

    const off = document.createElement("canvas");
    off.width = cols * cell;
    off.height = rows * cell;
    const octx = off.getContext("2d");

    // น้ำทะเลลึกพื้นหลังแผนที่ดาวเทียม
    octx.fillStyle = "#0a3350";
    octx.fillRect(0, 0, off.width, off.height);

    const basePalette = {
        blue: [14, 78, 114],
        gold: [198, 166, 112],
        cream: [98, 108, 120],
        crimson: [122, 54, 54],
        green: [54, 92, 46],
        darkgreen: [36, 68, 34],
        gray: [110, 120, 132],
        darkgray: [66, 72, 78]
    };

    // 1. วาดภูมิประเทศพื้นผิวธรรมชาติ (ไร้เส้นกริดหยาบ + ไล่เฉดสีออร์แกนิกตามพิกัด)
    for (let i = 0; i < mapGridCache.length; i++) {
        const t = mapGridCache[i];
        const px = (t.x - minX) * cell;
        const py = (maxY - t.y) * cell;
        const hash = (((t.x * 374761393) ^ (t.y * 668265263)) >>> 0);
        const jitter = ((hash % 15) - 7);
        const rgb = basePalette[t.color] || basePalette.green;

        const r = Math.max(0, Math.min(255, rgb[0] + jitter));
        const g = Math.max(0, Math.min(255, rgb[1] + jitter));
        const b = Math.max(0, Math.min(255, rgb[2] + Math.floor(jitter * 0.7)));
        octx.fillStyle = `rgb(${r},${g},${b})`;
        octx.fillRect(px, py, cell, cell);

        // เติมรายละเอียดธรรมชาติขนาดเล็ก (เรือนยอดต้นไม้ / คลื่นทะเล / เม็ดทราย / เงาหินผา)
        if (t.color === "green" || t.color === "darkgreen") {
            if (hash % 100 < 42) {
                const ox = px + 3 + (hash % (cell - 6));
                const oy = py + 3 + ((hash >> 4) % (cell - 6));
                const rad = 2.6 + (hash % 3);
                octx.fillStyle = "rgba(18, 38, 16, 0.42)";
                octx.beginPath(); octx.arc(ox + 1.5, oy + 1.8, rad, 0, Math.PI * 2); octx.fill();
                octx.fillStyle = t.color === "darkgreen" ? "rgba(44, 88, 38, 0.85)" : "rgba(68, 118, 52, 0.85)";
                octx.beginPath(); octx.arc(ox, oy, rad, 0, Math.PI * 2); octx.fill();
                octx.fillStyle = "rgba(116, 162, 84, 0.42)";
                octx.beginPath(); octx.arc(ox - 0.8, oy - 0.8, rad * 0.48, 0, Math.PI * 2); octx.fill();
            }
        } else if (t.color === "blue") {
            // ฟองคลื่นริมหาดเมื่อช่องน้ำติดแผ่นดิน
            const touchesLand = [
                mapGridLookup.get(`${t.x + 1},${t.y}`),
                mapGridLookup.get(`${t.x - 1},${t.y}`),
                mapGridLookup.get(`${t.x},${t.y + 1}`),
                mapGridLookup.get(`${t.x},${t.y - 1}`)
            ].some(nb => nb && nb.color !== "blue");
            if (touchesLand) {
                octx.fillStyle = "rgba(125, 211, 252, 0.34)";
                octx.fillRect(px, py, cell, cell);
                octx.fillStyle = "rgba(224, 242, 254, 0.45)";
                octx.fillRect(px + 2, py + 2, cell - 4, 2);
            }
        } else if (t.color === "gold") {
            octx.fillStyle = "rgba(245, 232, 200, 0.25)";
            octx.fillRect(px + (hash % 6), py + ((hash >> 3) % 8), 3, 1.5);
        }
    }

    // 2. วาดเงาและมิติความนูนของกำแพงคอนกรีต (gray) และหน้าผาหินภูเขา (darkgray)
    for (let i = 0; i < mapGridCache.length; i++) {
        const t = mapGridCache[i];
        if (t.where !== "wall") continue;
        const px = (t.x - minX) * cell;
        const py = (maxY - t.y) * cell;
        // เงาตกกระทบด้านขวาล่างแบบภาพถ่ายดาวเทียม
        octx.fillStyle = "rgba(4, 9, 18, 0.45)";
        octx.fillRect(px + 3, py + 3, cell, cell);

        if (t.color === "darkgray") {
            // ภูเขาหินไล่แสงเฉียง (Hillshade)
            const mg = octx.createLinearGradient(px, py, px + cell, py + cell);
            mg.addColorStop(0, "#6b737c");
            mg.addColorStop(0.55, "#4a515a");
            mg.addColorStop(1, "#2a3038");
            octx.fillStyle = mg;
            octx.fillRect(px, py, cell, cell);
        } else {
            // หลังคาบังเกอร์คอนกรีตคมชัดพร้อมขอบสว่าง
            octx.fillStyle = "#85909d";
            octx.fillRect(px, py, cell, cell);
            octx.strokeStyle = "rgba(226, 232, 240, 0.45)";
            octx.lineWidth = 1;
            octx.strokeRect(px + 0.5, py + 0.5, cell - 1, cell - 1);
        }
    }

    // 3. เส้นกริดพิกัดยุทธวิธีบางๆ ทุก 10 ช่อง
    octx.strokeStyle = "rgba(255, 255, 255, 0.08)";
    octx.lineWidth = 1;
    for (let x = minX; x <= maxX; x++) {
        if (x % 10 === 0) {
            const gx = (x - minX) * cell + 0.5;
            octx.beginPath(); octx.moveTo(gx, 0); octx.lineTo(gx, off.height); octx.stroke();
        }
    }
    for (let y = minY; y <= maxY; y++) {
        if (y % 10 === 0) {
            const gy = (maxY - y) * cell + 0.5;
            octx.beginPath(); octx.moveTo(0, gy); octx.lineTo(off.width, gy); octx.stroke();
        }
    }

    radarTerrainCanvas = off;
    radarTerrainSig = sig;
    return off;
}

let _radarFramePending = false;
function drawRadarCanvas() {
    if (_radarFramePending) return;
    _radarFramePending = true;
    requestAnimationFrame(() => {
        _radarFramePending = false;
        _drawRadarCanvasNow();
    });
}

function _drawRadarCanvasNow() {
    const canvas = document.getElementById("game-canvas");
    if (!canvas || !visualModeEnabled) return;

    // อัปเกรดเป็นความละเอียดสูง HiDPI 2x (272x272 บนกรอบ 136x136px) ให้ภาพเรดาร์คมกริบ!
    const cssSize = 136;
    const dpr = 2;
    if (canvas.width !== cssSize * dpr || canvas.height !== cssSize * dpr) {
        canvas.width = cssSize * dpr;
        canvas.height = cssSize * dpr;
        canvas.style.width = `${cssSize}px`;
        canvas.style.height = `${cssSize}px`;
    }

    const ctx = canvas.getContext("2d");
    ctx.save();
    ctx.scale(dpr, dpr);

    const w = cssSize;
    const h = cssSize;
    const now = Date.now();
    const cx = w / 2;
    const cy = h / 2;

    ctx.fillStyle = "#0a3350";
    ctx.fillRect(0, 0, w, h);

    const tileSize = 9.5;
    const radX = Math.ceil((w / tileSize) / 2) + 1;
    const radY = Math.ceil((h / tileSize) / 2) + 1;

    // วาดพื้นหลังแผนที่ดาวเทียมคมชัดที่ Bake ไว้แล้ว
    const satMap = bakeSatelliteRadarTerrain();
    if (satMap) {
        const cell = RADAR_BAKE_CELL;
        const { minX, maxY } = radarBakeBounds;
        const playerPxX = (playerState.x - minX + 0.5) * cell;
        const playerPxY = (maxY - playerState.y + 0.5) * cell;
        const viewTilesW = w / tileSize;
        const viewTilesH = h / tileSize;
        const srcW = viewTilesW * cell;
        const srcH = viewTilesH * cell;
        const srcX = playerPxX - srcW / 2;
        const srcY = playerPxY - srcH / 2;
        ctx.imageSmoothingEnabled = true;
        ctx.drawImage(satMap, srcX, srcY, srcW, srcH, 0, 0, w, h);
    }

    const rad = (playerState.angle || 0) * Math.PI / 180;
    const canvasAngle = rad - Math.PI / 2;

    // วงแหวนระยะเรดาร์ยุทธวิธี + กรวยแนวสายตา (Fog of War Vision Cone)
    ctx.strokeStyle = "rgba(56, 189, 248, 0.22)";
    ctx.lineWidth = 0.9;
    [30, 56].forEach(r => {
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.stroke();
    });

    const coneGrad = ctx.createRadialGradient(cx, cy, 2, cx, cy, 66);
    coneGrad.addColorStop(0, "rgba(56, 189, 248, 0.28)");
    coneGrad.addColorStop(1, "rgba(56, 189, 248, 0.02)");
    ctx.fillStyle = coneGrad;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, 66, canvasAngle - 0.55, canvasAngle + 0.55);
    ctx.closePath();
    ctx.fill();

    // วาดไอเทมที่ตกตามพื้น (อาวุธ = ม่วงฟ้า, กระสุน = เหลืองทอง)
    groundItems.forEach(it => {
        const dx = it.x - playerState.x;
        const dy = playerState.y - it.y;
        if (Math.abs(dx) <= radX && Math.abs(dy) <= radY) {
            const sx = cx + dx * tileSize;
            const sy = cy + dy * tileSize;
            ctx.fillStyle = it.type === "weapon" ? "#c084fc" : "#fde047";
            ctx.strokeStyle = "rgba(0,0,0,0.6)";
            ctx.lineWidth = 0.8;
            ctx.fillRect(sx - 2.6, sy - 2.6, 5.2, 5.2);
            ctx.strokeRect(sx - 2.6, sy - 2.6, 5.2, 5.2);
        }
    });

    // วาดเป้าซ้อมรบ
    worldTargets.forEach(t => {
        if (!t.alive) return;
        const dx = t.x - playerState.x;
        const dy = playerState.y - t.y;
        if (Math.abs(dx) <= radX && Math.abs(dy) <= radY) {
            const sx = cx + dx * tileSize;
            const sy = cy + dy * tileSize;
            ctx.fillStyle = t.is_dummy ? "#f59e0b" : "#ef4444";
            ctx.beginPath();
            ctx.arc(sx, sy, 3.2, 0, Math.PI * 2);
            ctx.fill();
        }
    });

    // วาดคลื่นเสียงปืนศัตรู (PUBG Mobile Sound Blips — ขยายออกแล้วจางหาย)
    radarSoundBlips = radarSoundBlips.filter(b => (now - b.createdAt) < b.durationMs);
    radarSoundBlips.forEach(b => {
        const dx = b.x - playerState.x;
        const dy = playerState.y - b.y;
        if (Math.abs(dx) <= radX + 2 && Math.abs(dy) <= radY + 2) {
            const sx = Math.max(8, Math.min(w - 8, cx + dx * tileSize));
            const sy = Math.max(8, Math.min(h - 8, cy + dy * tileSize));
            const prog = (now - b.createdAt) / b.durationMs;
            const alpha = Math.max(0, 1 - prog);
            const radius = 5 + prog * 15;
            ctx.strokeStyle = b.kind === "downed"
                ? `rgba(250, 204, 21, ${alpha.toFixed(2)})`
                : `rgba(239, 68, 68, ${alpha.toFixed(2)})`;
            ctx.lineWidth = 1.8;
            ctx.beginPath();
            ctx.arc(sx, sy, radius, 0, Math.PI * 2);
            ctx.stroke();

            ctx.fillStyle = `rgba(248, 113, 113, ${(alpha * 0.9).toFixed(2)})`;
            ctx.beginPath();
            ctx.arc(sx, sy, 2.8, 0, Math.PI * 2);
            ctx.fill();
        }
    });

    // วาดเพื่อนร่วมทีม (เห็นตลอด) และศัตรู (เฉพาะที่ผ่านกติกา Fair Play Fog of War!)
    otherPlayers.forEach(p => {
        const sameTeam = p.team === playerState.team;
        if (!sameTeam && !isEnemyVisibleFairPlay(p)) {
            return;
        }
        const dx = p.x - playerState.x;
        const dy = playerState.y - p.y;
        if (Math.abs(dx) <= radX && Math.abs(dy) <= radY) {
            const sx = cx + dx * tileSize;
            const sy = cy + dy * tileSize;
            if (!p.alive) {
                if (sameTeam) {
                    const pulse = 5.5 + Math.sin(now * 0.008) * 2.2;
                    const waitS = computeMemberReviveSec(p);
                    ctx.strokeStyle = waitS <= 0 ? "#4ade80" : "#facc15";
                    ctx.lineWidth = 1.8;
                    ctx.beginPath();
                    ctx.arc(sx, sy, pulse, 0, Math.PI * 2);
                    ctx.stroke();
                    ctx.fillStyle = waitS <= 0 ? "#22c55e" : "#facc15";
                } else {
                    ctx.fillStyle = "#64748b";
                }
            } else {
                ctx.fillStyle = sameTeam ? "#22c55e" : "#ef4444";
            }
            ctx.beginPath();
            ctx.arc(sx, sy, 3.8, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = "rgba(0,0,0,0.75)";
            ctx.lineWidth = 1;
            ctx.stroke();

            ctx.font = "bold 8.5px Sarabun, sans-serif";
            ctx.textAlign = "center";
            const nm = (p.username || "").slice(0, 10);
            ctx.strokeStyle = "rgba(0,0,0,0.85)";
            ctx.lineWidth = 2.2;
            ctx.strokeText(nm, sx, sy - 6.5);
            ctx.fillStyle = sameTeam ? "#dcfce7" : "#fecaca";
            ctx.fillText(nm, sx, sy - 6.5);
        }
    });

    // วาดลูกศรตัวผู้เล่นคมชัดสไตล์ GPS/PUBG
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(rad);
    ctx.fillStyle = "#00f0ff";
    ctx.strokeStyle = "#020617";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(0, -6.8);
    ctx.lineTo(4.6, 5.2);
    ctx.lineTo(0, 2.5);
    ctx.lineTo(-4.6, 5.2);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();

    // เข็มทิศ N / E / S / W ขอบเรดาร์คมชัด
    ctx.font = "800 8px sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "rgba(248, 113, 113, 0.92)";
    ctx.fillText("N", cx, 7);
    ctx.fillStyle = "rgba(203, 213, 225, 0.65)";
    ctx.fillText("S", cx, h - 18);
    ctx.fillText("W", 7, cy);
    ctx.fillText("E", w - 7, cy);

    ctx.restore();
}

// ==========================================
//  MOBILE DUAL-MODE SYSTEM
//    1. โหมดคนตาบอด (Blind Accessible Touch & Gesture Mode)
//    2. โหมดคนตาดี 3D (Sighted 3D Action HUD Mode)
//    3. โหมดคอมพิวเตอร์ (Desktop Standard Mode)
// ==========================================
let currentUIMode = "desktop";
let quickTrackIndices = { player: -1, item: -1, location: -1 };
let blindGesturePadVisible = false;

function vibrateHaptic(pattern = 18) {
    try {
        if (navigator.vibrate) {
            navigator.vibrate(pattern);
        }
    } catch (e) {}
}

function setUIMode(mode, announce = true) {
    if (!["blind_mobile", "sighted_mobile", "desktop"].includes(mode)) {
        mode = "desktop";
    }
    currentUIMode = mode;
    try {
        localStorage.setItem("pk_ui_mode", mode);
    } catch (e) {}

    document.body.classList.remove("mode-blind-mobile", "mode-sighted-mobile", "mode-desktop");
    const blindPanel = document.getElementById("blind-mobile-panel");
    const canvasWrap = document.getElementById("canvas-wrapper");
    const visualHud = document.getElementById("visual-hud-bar");

    const btnBlind = document.getElementById("mode-btn-blind");
    const btnSighted = document.getElementById("mode-btn-sighted");
    const btnDesktop = document.getElementById("mode-btn-desktop");
    if (btnBlind) btnBlind.classList.toggle("active", mode === "blind_mobile");
    if (btnSighted) btnSighted.classList.toggle("active", mode === "sighted_mobile");
    if (btnDesktop) btnDesktop.classList.toggle("active", mode === "desktop");

    if (mode === "blind_mobile") {
        document.body.classList.add("mode-blind-mobile");
        // เอา role="application" ออกจาก body ในโหมดมือถือเพื่อให้ TalkBack/VoiceOver อ่าน aria-live และสำรวจปุ่มได้ปกติ
        document.body.removeAttribute("role");
        visualModeEnabled = false;
        if (blindPanel) blindPanel.style.display = "flex";
        if (canvasWrap) canvasWrap.style.display = "none";
        if (visualHud) visualHud.style.display = "none";
        updateBlindTTSToggleUI();
        setTimeout(() => focusGameStage(), 80);
        if (announce) {
            vibrateHaptic([25, 40, 25]);
            announceToPlayer("เปิดโหมดคนตาบอดสำหรับโทรศัพท์: รองรับทั้งแป้นพิมพ์บลูทูธและปุ่มสัมผัสขนาดใหญ่พิเศษ หากใช้แป้นพิมพ์บลูทูธให้แตะสองครั้งที่ช่องควบคุมด้วยแป้นพิมพ์บลูทูธด้านบนสุด หรือกด Shift บวก S เพื่อเปิดเสียงอ่านในตัว", false);
        }
    } else if (mode === "sighted_mobile") {
        document.body.classList.add("mode-sighted-mobile");
        document.body.removeAttribute("role");
        visualModeEnabled = true;
        if (blindPanel) blindPanel.style.display = "none";
        if (canvasWrap) canvasWrap.style.display = "flex";
        if (visualHud) visualHud.style.display = "none";
        const triggerResize3D = () => {
            window.dispatchEvent(new Event("resize"));
            if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.onResize === "function") {
                window.Tactical3DRenderer.onResize();
            }
            drawRadarCanvas();
        };
        requestAnimationFrame(triggerResize3D);
        setTimeout(triggerResize3D, 80);
        if (announce) {
            vibrateHaptic(25);
            announceToPlayer("เปิดโหมดคนตาดี 3 มิติสำหรับโทรศัพท์ 3 โซน: จอสมรภูมิด้านบน ปุ่มยิงและสล็อตอาวุธ 1-6 ด้านซ้ายล่าง และแผงเดินพร้อมปุ่ม Enter ด้านขวาล่าง", false);
        }
    } else {
        document.body.classList.add("mode-desktop");
        document.body.setAttribute("role", "application");
        visualModeEnabled = true;
        if (blindPanel) blindPanel.style.display = "none";
        if (canvasWrap) canvasWrap.style.display = "flex";
        if (visualHud) visualHud.style.display = "none";
        setTimeout(() => {
            window.dispatchEvent(new Event("resize"));
            if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.onResize === "function") {
                window.Tactical3DRenderer.onResize();
            }
            drawRadarCanvas();
            focusGameStage();
        }, 60);
        if (announce) {
            announceToPlayer("เปิดโหมดคอมพิวเตอร์มาตรฐาน", false);
        }
    }
    updateMobileDualHUD();
}
window.setUIMode = setUIMode;

function updateMobileDualHUD() {
    const dirName = getDirectionName(playerState.angle);
    const curW = getCurrentWeapon();

    // 1. อัปเดตแถบสถานะบนจอ 3D ของโหมดคนตาดี
    const sightedHpLabel = document.getElementById("sighted-hp-label");
    const sightedHpFill = document.getElementById("sighted-hp-bar-fill");
    const sightedCoordsLabel = document.getElementById("sighted-coords-label");
    const sightedWeaponLine = document.getElementById("sighted-weapon-summary");
    const sightedMatchPill = document.getElementById("sighted-match-pill");

    const pct = Math.max(0, Math.min(100, ((playerState.hp || 0) / (playerState.max_hp || 1000)) * 100));
    const teamBadge = playerState.team === "bravo" ? " ผู้ก่อการร้าย" : " หน่วยรบพิเศษ";
    const displayName = playerState.username ? `${playerState.username}(${playerState.team === "bravo" ? "ผู้ก่อการร้าย" : "หน่วยรบพิเศษ"})` : teamBadge;
    const bloodBags = playerState.blood_bags !== undefined ? playerState.blood_bags : 10;
    if (sightedHpLabel) {
        sightedHpLabel.innerText = playerState.alive === false
            ? ` ${displayName} - รอเพื่อนชุบ`
            : ` ${playerState.hp}/${playerState.max_hp} |  ${bloodBags} ถุง | Lv.${playerState.level || 1}`;
    }
    if (sightedHpFill) {
        sightedHpFill.style.width = `${pct}%`;
        sightedHpFill.style.background = pct < 35
            ? "linear-gradient(90deg, #dc2626, #f87171)"
            : "linear-gradient(90deg, #22c55e, #4ade80)";
    }
    if (sightedCoordsLabel) {
        sightedCoordsLabel.innerText = ` (${playerState.x}, ${playerState.y}) ${dirName.replace("ทิศ", "")}`;
    }
    if (sightedMatchPill) {
        if (isBattleRoom() && matchSummary) {
            const rNum = matchSummary.round_num || 1;
            const maxR = matchSummary.max_rounds || 5;
            const aW = matchSummary.alpha_wins || 0;
            const bW = matchSummary.bravo_wins || 0;
            sightedMatchPill.style.display = "inline-flex";
            sightedMatchPill.innerText = `รอบ ${rNum}/${maxR} | ทหาร ${aW}-${bW} ก่อการร้าย`;
        } else {
            sightedMatchPill.style.display = "none";
        }
    }
    if (sightedWeaponLine && curW) {
        if (curW.empty) {
            sightedWeaponLine.innerText = ` [${curW.slot_num}] สล็อตว่าง`;
        } else if (curW.requires_ammo) {
            sightedWeaponLine.innerText = ` [${curW.slot_num}] ${curW.thai_name} (${curW.chamber_ammo}/${curW.max_ammo} | สำรอง ${curW.reserve_ammo})`;
        } else {
            sightedWeaponLine.innerText = ` [${curW.slot_num}] ${curW.thai_name} (ประชิด)`;
        }
    }

    // 2. อัปเดตสล็อตอาวุธ 1-6 ทั้งในโหมดคนตาบอด, โหมดเดสก์ท็อป และโหมดคนตาดี 3 โซน (#sm-slot-1..6)
    for (let i = 1; i <= 6; i++) {
        const key = String(i);
        const s = (playerState.slots && playerState.slots[key]) ? playerState.slots[key] : null;
        const isCurrent = String(playerState.current_slot) === key;
        const isEmpty = !s || Boolean(s.empty);
        const shortName = isEmpty ? "ว่าง" : (s.thai_name || "อาวุธ").split(" ")[0];
        const ammoTag = (!isEmpty && s.requires_ammo) ? ` (${s.chamber_ammo}/${s.max_ammo})` : "";

        const blindSlotBtn = document.getElementById(`blind-slot-${key}`);
        if (blindSlotBtn) {
            blindSlotBtn.classList.toggle("active", isCurrent);
            blindSlotBtn.innerText = `${key}: ${shortName}${ammoTag}`;
            const fullDesc = isEmpty
                ? `สล็อตอาวุธ ${key} ว่างเปล่า`
                : `สล็อตอาวุธ ${key} ${s.thai_name}${s.requires_ammo ? ` กระสุน ${s.chamber_ammo} ทับ ${s.max_ammo}` : ""}`;
            blindSlotBtn.setAttribute("aria-label", fullDesc);
        }

        const sightedSlotBtn = document.getElementById(`sighted-slot-${key}`);
        if (sightedSlotBtn) {
            sightedSlotBtn.classList.toggle("active", isCurrent);
            const nameSpan = sightedSlotBtn.querySelector(".slot-name");
            if (nameSpan) {
                nameSpan.innerText = isEmpty ? "ว่าง" : `${shortName}${s.requires_ammo ? ` ${s.chamber_ammo}` : ""}`;
            }
        }

        const smSlotBtn = document.getElementById(`sm-slot-${key}`);
        if (smSlotBtn) {
            smSlotBtn.classList.toggle("active", isCurrent);
            smSlotBtn.classList.toggle("empty", isEmpty);
            const smNameEl = smSlotBtn.querySelector(".sm-slot-name");
            const smAmmoEl = smSlotBtn.querySelector(".sm-slot-ammo");
            if (smNameEl) {
                smNameEl.textContent = isEmpty ? "ว่าง" : shortName;
            }
            if (smAmmoEl) {
                smAmmoEl.textContent = isEmpty ? "-" : (s.requires_ammo ? `${s.chamber_ammo}/${s.max_ammo}` : "ประชิด");
            }
            const smDesc = isEmpty
                ? `สล็อต ${key} ว่าง`
                : `สล็อต ${key} ${s.thai_name}${s.requires_ammo ? ` กระสุน ${s.chamber_ammo}/${s.max_ammo}` : ""} แตะเลือก แตะค้างเพื่อทิ้ง`;
            smSlotBtn.setAttribute("aria-label", smDesc);
        }
    }

    // 3. อัปเดตปุ่ม Context Action อัจฉริยะ (ชุบชีวิตเพื่อน / เก็บของบนพื้น / โต้ตอบ)
    const downedHere = otherPlayers.filter(
        p => p.team === playerState.team && !p.alive && p.x === playerState.x && p.y === playerState.y
    );
    const itemsHere = groundItems.filter(it => it.x === playerState.x && it.y === playerState.y);
    const sightedCtxBtn = document.getElementById("sighted-context-btn");
    if (sightedCtxBtn) {
        sightedCtxBtn.classList.remove("highlight-loot", "highlight-revive");
        if (downedHere.length > 0) {
            sightedCtxBtn.classList.add("highlight-revive");
            sightedCtxBtn.innerText = ` ชุบ ${downedHere[0].username}!`;
        } else if (itemsHere.length > 0) {
            sightedCtxBtn.classList.add("highlight-loot");
            sightedCtxBtn.innerText = ` เก็บของ (${itemsHere.length})`;
        } else {
            sightedCtxBtn.innerText = ` เมนู / เก็บของ`;
        }
    }
}

function blindSelectSlot(slotKey) {
    ensureAudioContext();
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    vibrateHaptic(20);
    selectWeaponSlot(slotKey);
}
window.blindSelectSlot = blindSelectSlot;

function blindQuickCycleTrack(kind) {
    ensureAudioContext();
    if (isAnyRoundLocked()) {
        notifyRoundLockout();
        return;
    }
    vibrateHaptic([20, 30, 20]);

    if (kind === "player") {
        if (otherPlayers.length === 0) {
            announceToPlayer("ไม่พบผู้เล่นหรือบอทคนอื่นในสมรภูมิ");
            return;
        }
        const sorted = [...otherPlayers].sort((a, b) => {
            const da = Math.hypot(a.x - playerState.x, a.y - playerState.y);
            const db = Math.hypot(b.x - playerState.x, b.y - playerState.y);
            return da - db;
        });
        quickTrackIndices.player = (quickTrackIndices.player + 1) % sorted.length;
        const p = sorted[quickTrackIndices.player];
        const sameTeam = p.team === playerState.team;
        startTrackingTarget({
            kind: "player",
            id: p.username,
            name: `${sameTeam ? "เพื่อน" : "ข้าศึก"} ${p.username}`,
            x: p.x,
            y: p.y,
            sfx: "beep.ogg"
        });
        return;
    }

    if (kind === "item") {
        if (groundItems.length === 0) {
            announceToPlayer("ไม่พบไอเทมตกอยู่บนพื้นในขณะนี้");
            return;
        }
        const sorted = [...groundItems].sort((a, b) => {
            const da = Math.hypot(a.x - playerState.x, a.y - playerState.y);
            const db = Math.hypot(b.x - playerState.x, b.y - playerState.y);
            return da - db;
        });
        quickTrackIndices.item = (quickTrackIndices.item + 1) % sorted.length;
        const it = sorted[quickTrackIndices.item];
        startTrackingTarget({
            kind: "item",
            id: it.uid,
            name: it.name,
            x: it.x,
            y: it.y,
            sfx: "beep.ogg"
        });
        return;
    }

    if (kind === "location") {
        if (mapLandmarks.length === 0) return;
        const sorted = [...mapLandmarks].sort((a, b) => {
            const da = Math.hypot(a.x - playerState.x, a.y - playerState.y);
            const db = Math.hypot(b.x - playerState.x, b.y - playerState.y);
            return da - db;
        });
        quickTrackIndices.location = (quickTrackIndices.location + 1) % sorted.length;
        const loc = sorted[quickTrackIndices.location];
        startTrackingTarget({
            kind: "location",
            id: loc.id,
            name: loc.name,
            x: loc.x,
            y: loc.y,
            sfx: "beep.ogg"
        });
    }
}
window.blindQuickCycleTrack = blindQuickCycleTrack;

function blindAct(cmd) {
    ensureAudioContext();
    const action = String(cmd || "").trim();
    vibrateHaptic(18);

    const lockedGameplayActions = [
        "forward", "backward", "strafe_left", "strafe_right",
        "turn_left", "turn_right", "face_north", "turn_back",
        "reload", "pickup", "drop", "blood_bag", "medkit", "smart_action", "check_dist"
    ];
    if (isAnyRoundLocked() && lockedGameplayActions.includes(action)) {
        notifyRoundLockout();
        return;
    }

    if (["forward", "backward", "strafe_left", "strafe_right"].includes(action)) {
        stepMove(action);
        return;
    }
    if (["turn_left", "turn_right", "face_north", "turn_back"].includes(action)) {
        turnPlayer(action);
        return;
    }
    if (action === "reload") {
        triggerReloadWeapon();
        return;
    }
    if (action === "pickup") {
        pickupGroundItem();
        return;
    }
    if (action === "drop") {
        dropWeaponSlot();
        return;
    }
    if (action === "blood_bag" || action === "medkit") {
        useBloodBag();
        return;
    }
    if (action === "smart_action") {
        interactCurrentTile();
        return;
    }
    if (action === "check_dist") {
        checkTrackedDistance();
        return;
    }
    if (action === "coords") {
        checkCoordinates();
        return;
    }
    if (action === "hp") {
        checkHP();
        return;
    }
    if (action === "chamber") {
        checkChamber();
        return;
    }
    if (action === "mag") {
        checkMagazine();
        return;
    }
    if (action === "chat_prev") {
        navigateFilteredChat(-1);
        return;
    }
    if (action === "chat_next") {
        navigateFilteredChat(1);
        return;
    }
    if (action === "chat_latest") {
        navigateFilteredChat(1, true);
        return;
    }
    if (action === "chat_filter_next") {
        cycleChatFilter(1);
        return;
    }
    if (action === "chat_filter_prev") {
        cycleChatFilter(-1);
        return;
    }
    if (action === "chat_channel_next") {
        cycleSendChannel();
        return;
    }
}
window.blindAct = blindAct;

function toggleBlindGesturePad() {
    blindGesturePadVisible = !blindGesturePadVisible;
    const pad = document.getElementById("blind-gesture-pad");
    const btn = document.getElementById("blind-toggle-gesture-btn");
    if (pad) pad.style.display = blindGesturePadVisible ? "flex" : "none";
    if (btn) {
        btn.classList.toggle("active", blindGesturePadVisible);
        btn.innerText = blindGesturePadVisible
            ? " ปิดแผ่นปัดนิ้วมือเดียว (กำลังเปิดใช้งาน)"
            : " เปิดแผ่นสัมผัสปัดนิ้วมือเดียว (ปัดเดิน / แตะยิง / แตะคู่เช็คระยะ)";
    }
    vibrateHaptic(25);
    announceToPlayer(
        blindGesturePadVisible
            ? "เปิดแผ่นสัมผัสปัดนิ้วสั่งการ: ปัดขึ้นเดินหน้า ปัดลงถอยหลัง ปัดซ้ายหันซ้าย ปัดขวาหันขวา แตะ 1 ครั้งยิง แตะ 2 ครั้งเช็คระยะ แตะค้างเติมกระสุน"
            : "ปิดแผ่นสัมผัสปัดนิ้วสั่งการ",
        false
    );
}
window.toggleBlindGesturePad = toggleBlindGesturePad;

function toggleBlindMicLatch() {
    ensureAudioContext();
    const locked = window.toggleVoiceMicLock();
    vibrateHaptic(locked ? [30, 50, 30] : 25);
}
window.toggleBlindMicLatch = toggleBlindMicLatch;

function toggleSightedFullscreen() {
    const el = document.getElementById("viewport-3d-shell") || document.documentElement;
    if (!document.fullscreenElement) {
        if (el.requestFullscreen) el.requestFullscreen().catch(() => {});
    } else {
        if (document.exitFullscreen) document.exitFullscreen().catch(() => {});
    }
    setTimeout(() => {
        window.dispatchEvent(new Event("resize"));
        if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.onResize === "function") {
            window.Tactical3DRenderer.onResize();
        }
    }, 120);
}
window.toggleSightedFullscreen = toggleSightedFullscreen;

function bindInstantTouchButton(el, handler) {
    if (!el || typeof handler !== "function") return;
    el.addEventListener("pointerdown", (e) => {
        if (e.cancelable) e.preventDefault();
        ensureAudioContext();
        vibrateHaptic(18);
        el.classList.add("pressed");
        handler(e);
    });
    const clearPress = () => el.classList.remove("pressed");
    el.addEventListener("pointerup", clearPress);
    el.addEventListener("pointercancel", clearPress);
    el.addEventListener("pointerleave", clearPress);
    el.addEventListener("click", (e) => {
        // รองรับการกดผ่านคีย์บอร์ด (detail === 0) โดยไม่ให้เกิดการทริกเกอร์ซ้ำหลัง pointerdown
        if (e.detail === 0) {
            ensureAudioContext();
            handler(e);
        } else {
            e.preventDefault();
        }
    });
}

function dispatchBlindBluetoothChar(ch) {
    if (!ch) return;
    ensureAudioContext();
    const c = String(ch);
    const low = c.toLowerCase();

    if (currentMode === "menu") {
        if (c === " " || c === "\n" || c === "\r") {
            const cur = activeMenu[menuIndex];
            if (cur && typeof cur.action === "function") cur.action();
        }
        return;
    }

    if (c === " ") { triggerFire(false); return; }
    if (low === "q" || c === "ๆ" || c === "๐") { turnPlayer("turn_left"); return; }
    if (low === "e" || c === "ำ" || c === "ฎ") { turnPlayer("turn_right"); return; }
    if (low === "w" || c === "ไ") { turnPlayer("face_north"); return; }
    if (["1", "2", "3", "4", "5", "6"].includes(c)) { selectWeaponSlot(c); return; }
    const thSlot = { "ๅ": "1", "-": "3", "ภ": "4", "ถ": "5", "ุ": "6" }[c];
    if (thSlot) { selectWeaponSlot(thSlot); return; }
    if (low === "r" || c === "พ" || c === "ฑ") { triggerReloadWeapon(); return; }
    if (low === "a" || c === "ฟ" || c === "ฤ") { checkMagazine(); return; }
    if (low === "z" || c === "ผ" || c === "(") { checkChamber(); return; }
    if (low === "c" || c === "แ" || c === "ฉ") { checkCoordinates(); return; }
    if (low === "h" || c === "้" || c === "็") { checkHP(); return; }
    if (low === "l" || c === "ส" || c === "ศ") { checkLevelAndExp(); return; }
    if (low === "f" || c === "ด" || c === "โ") { pickupGroundItem(); return; }
    if (low === "m" || c === "ท" || c === "?") { useBloodBag(); return; }
    if (low === "b" || c === "ิ" || c === "ฺ") { handleKeyBAction(); return; }
    if (low === "i" || c === "ร" || c === "ณ") { openTrackItemsMenu(); return; }
    if (low === "p" || c === "ย" || c === "ญ") { openTrackPlayersMenu(); return; }
    if (low === "v" || c === "อ" || c === "ฮ") { openTrackLocationsMenu(); return; }
    if (low === "d" || c === "ก" || c === "ฏ") { checkTrackedDistance(); return; }
    if (low === "o" || c === "น" || c === "ฯ") { openOnlinePlayersMenu(); return; }
    if (c === "/" || c === "ฝ") { openChatForm(); return; }
    if (c === "\\" || c === "ฃ" || c === "ฅ") { cycleSendChannel(); return; }
    if (c === "[" || c === "บ") { cycleChatFilter(-1); return; }
    if (c === "]" || c === "ล") { cycleChatFilter(1); return; }
    if (c === "," || c === "<" || c === "ม" || c === "ฒ") { navigateFilteredChat(-1, c === "<" || c === "ฒ"); return; }
    if (c === "." || c === ">" || c === "ใ" || c === "ฬ") { navigateFilteredChat(1, c === ">" || c === "ฬ"); return; }
    if ((low === "g" || c === "เ") && currentRoomStatus === "waiting") {
        if (isRoomCreator) hostStartMatchNow();
        else announceToPlayer(`เฉพาะเจ้าของห้อง (${currentRoomCreator}) เท่านั้นที่สามารถกดเริ่มการรบได้`);
        return;
    }
    if (c === "S" || c === "ฆ") { toggleBlindBuiltInTTS(); return; }
}

function initMobileTouchSystems() {
    // 0. ช่องรับแป้นพิมพ์บลูทูธในโหมดคนตาบอด (#blind-bt-kbd-input) และโหมดคนตาดีบนโทรศัพท์ (#sighted-bt-kbd-input)
    // รองรับทั้ง iOS VoiceOver (ปิด QuickNav อัตโนมัติเมื่อโฟกัส) และ Android TalkBack + IME keyCode=229
    ["blind-bt-kbd-input", "sighted-bt-kbd-input"].forEach((inpId) => {
        const btInput = document.getElementById(inpId);
        if (!btInput) return;
        if (inpId === "blind-bt-kbd-input") {
            updateBlindTTSToggleUI();
            btInput.addEventListener("focus", () => {
                ensureAudioContext();
                btInput.value = "";
                if (currentUIMode === "blind_mobile" && currentMode === "map") {
                    announceToPlayer("พร้อมควบคุมด้วยแป้นพิมพ์บลูทูธแล้ว กดลูกศรเดิน กด Q E หันตัว กด Space ยิง กด Enter เปิดเมนู", false);
                }
            });
        } else {
            btInput.addEventListener("focus", () => {
                ensureAudioContext();
                btInput.value = "";
            });
        }
        btInput.addEventListener("input", () => {
            const val = btInput.value || "";
            btInput.value = "";
            if (!val) return;
            // หาก keydown เพิ่งจัดการปุ่มนี้ไปแล้วใน < 60ms ไม่ต้องซ้ำ (กรณี Android IME 229 จะไม่ผ่าน keydown)
            if (Date.now() - lastBtKeydownHandledTs < 60) return;
            for (const ch of val) {
                dispatchBlindBluetoothChar(ch);
            }
        });
    });

    // 1. ปุ่มยิงแบบกดค้าง (Hold-to-Auto-Fire) + รองรับ TalkBack/VoiceOver Double-Tap (click)
    ["blind-fire-btn", "sighted-fire-btn", "sm-btn-fire"].forEach(btnId => {
        const fireBtn = document.getElementById(btnId);
        if (!fireBtn) return;

        let lastPointerFireTs = 0;
        const startFire = (e) => {
            if (e && e.cancelable) e.preventDefault();
            lastPointerFireTs = Date.now();
            ensureAudioContext();
            if (isAnyRoundLocked()) {
                notifyRoundLockout();
                return;
            }
            vibrateHaptic(32);
            fireBtn.classList.add("firing");
            spaceHeld = true;
            triggerFire(false);
            startAutoFireLoop();
        };
        const stopFire = () => {
            fireBtn.classList.remove("firing");
            spaceHeld = false;
            stopAutoFireLoop();
        };

        activeTouchCleanupFns.add(stopFire);
        fireBtn.addEventListener("pointerdown", startFire);
        fireBtn.addEventListener("pointerup", stopFire);
        fireBtn.addEventListener("pointercancel", stopFire);
        fireBtn.addEventListener("pointerleave", stopFire);
        fireBtn.addEventListener("lostpointercapture", stopFire);
        // รองรับการแตะสองครั้งด้วย TalkBack / VoiceOver ซึ่งส่ง event 'click' โดยตรง
        fireBtn.addEventListener("click", (e) => {
            if (Date.now() - lastPointerFireTs < 350) return;
            ensureAudioContext();
            if (isAnyRoundLocked()) {
                notifyRoundLockout();
                return;
            }
            vibrateHaptic(32);
            triggerFire(false);
        });
    });

    // 2. ปุ่มเดินแบบกดค้างเพื่อก้าวต่อเนื่องในโหมดคนตาบอด (หน่วง 260ms เพื่อไม่ให้ชนกับการแตะสองครั้งของ TalkBack/VoiceOver)
    let holdMoveDelayTimer = null;
    let holdMoveInterval = null;
    const stopBlindHoldMove = () => {
        if (holdMoveDelayTimer) {
            clearTimeout(holdMoveDelayTimer);
            holdMoveDelayTimer = null;
        }
        if (holdMoveInterval) {
            clearInterval(holdMoveInterval);
            holdMoveInterval = null;
        }
    };
    activeTouchCleanupFns.add(stopBlindHoldMove);
    document.querySelectorAll("[data-hold-move]").forEach(btn => {
        const moveAction = btn.getAttribute("data-hold-move");
        const startHoldMove = () => {
            if (isAnyRoundLocked()) {
                notifyRoundLockout();
                return;
            }
            stopBlindHoldMove();
            holdMoveDelayTimer = setTimeout(() => {
                holdMoveInterval = setInterval(() => {
                    if (isAnyRoundLocked()) {
                        stopBlindHoldMove();
                        notifyRoundLockout();
                        return;
                    }
                    stepMove(moveAction);
                }, 220);
            }, 260);
        };
        btn.addEventListener("pointerdown", startHoldMove);
        btn.addEventListener("pointerup", stopBlindHoldMove);
        btn.addEventListener("pointercancel", stopBlindHoldMove);
        btn.addEventListener("pointerleave", stopBlindHoldMove);
    });

    // 3. ปุ่มไมค์ Push-to-Talk แบบกดค้างเพื่อพูด
    ["blind-ptt-hold-btn", "sighted-ptt-btn"].forEach(btnId => {
        const pttBtn = document.getElementById(btnId);
        if (!pttBtn) return;
        const startPTT = (e) => {
            if (e && e.cancelable) e.preventDefault();
            vibrateHaptic(30);
            pttBtn.classList.add("recording");
            window.startVoiceRecording();
        };
        const stopPTT = () => {
            pttBtn.classList.remove("recording");
            if (!window.isVoiceMicLocked) {
                window.stopVoiceRecording();
            }
        };
        activeTouchCleanupFns.add(stopPTT);
        pttBtn.addEventListener("pointerdown", startPTT);
        pttBtn.addEventListener("pointerup", stopPTT);
        pttBtn.addEventListener("pointercancel", stopPTT);
        pttBtn.addEventListener("pointerleave", stopPTT);
    });

    // 4. แผ่นสัมผัสปัดนิ้วสั่งการมือเดียวสำหรับคนตาบอด (#blind-gesture-pad)
    const gesturePad = document.getElementById("blind-gesture-pad");
    const gestureFeedback = document.getElementById("blind-gesture-feedback");
    if (gesturePad) {
        let startX = 0;
        let startY = 0;
        let startTime = 0;
        let longPressTimer = null;
        let longPressTriggered = false;
        let lastTapTime = 0;
        let singleTapTimer = null;

        const showFeedback = (txt) => {
            if (gestureFeedback) gestureFeedback.innerText = txt;
        };

        const cleanupGestureTimers = () => {
            if (longPressTimer) {
                clearTimeout(longPressTimer);
                longPressTimer = null;
            }
            if (singleTapTimer) {
                clearTimeout(singleTapTimer);
                singleTapTimer = null;
            }
        };
        activeTouchCleanupFns.add(cleanupGestureTimers);

        gesturePad.addEventListener("pointerdown", (e) => {
            if (e.cancelable) e.preventDefault();
            ensureAudioContext();
            if (isAnyRoundLocked()) {
                notifyRoundLockout();
                return;
            }
            startX = e.clientX;
            startY = e.clientY;
            startTime = Date.now();
            longPressTriggered = false;
            if (longPressTimer) clearTimeout(longPressTimer);
            longPressTimer = setTimeout(() => {
                longPressTriggered = true;
                vibrateHaptic([35, 45, 35]);
                showFeedback(" แตะค้าง: บรรจุกระสุน (R)");
                triggerReloadWeapon();
            }, 460);
        });

        gesturePad.addEventListener("pointermove", (e) => {
            if (!longPressTimer) return;
            if (Math.hypot(e.clientX - startX, e.clientY - startY) > 22) {
                clearTimeout(longPressTimer);
                longPressTimer = null;
            }
        });

        gesturePad.addEventListener("pointerup", (e) => {
            if (longPressTimer) {
                clearTimeout(longPressTimer);
                longPressTimer = null;
            }
            if (longPressTriggered) return;
            if (isAnyRoundLocked()) {
                notifyRoundLockout();
                return;
            }

            const dx = e.clientX - startX;
            const dy = e.clientY - startY;
            const dist = Math.hypot(dx, dy);

            if (dist >= 32) {
                if (Math.abs(dy) >= Math.abs(dx)) {
                    if (dy < 0) {
                        vibrateHaptic(18);
                        showFeedback("⬆ ปัดขึ้น: เดินหน้า 1 ก้าว");
                        stepMove("forward");
                    } else {
                        vibrateHaptic(18);
                        showFeedback("⬇ ปัดลง: ถอยหลัง 1 ก้าว");
                        stepMove("backward");
                    }
                } else {
                    if (dx < 0) {
                        vibrateHaptic(22);
                        showFeedback("↶ ปัดซ้าย: หันซ้าย");
                        blindAct("turn_left");
                    } else {
                        vibrateHaptic(22);
                        showFeedback("↷ ปัดขวา: หันขวา");
                        blindAct("turn_right");
                    }
                }
                return;
            }

            // แตะสั้น (Single Tap = ยิงอาวุธ | Double Tap = เช็คระยะเป้าหมาย D)
            const now = Date.now();
            if (now - lastTapTime < 280) {
                lastTapTime = 0;
                if (singleTapTimer) {
                    clearTimeout(singleTapTimer);
                    singleTapTimer = null;
                }
                vibrateHaptic([22, 35, 22]);
                showFeedback(" แตะ 2 ครั้ง: เช็คระยะเป้าหมาย (D)");
                checkTrackedDistance();
            } else {
                lastTapTime = now;
                singleTapTimer = setTimeout(() => {
                    vibrateHaptic(30);
                    showFeedback(" แตะ 1 ครั้ง: ยิงอาวุธ");
                    triggerFire(false);
                }, 230);
            }
        });
    }

    // 5. แผงควบคุม Sighted Mobile 3 โซน — Zone 2 ซ้ายล่าง: จอยสติ๊กเดินแบบ RoV + ปุ่มหันซ้าย/ขวา และ Zone 3 ขวาล่าง: ปุ่ม Enter อัจฉริยะ
    bindInstantTouchButton(document.getElementById("sm-btn-enter"), () => {
        interactCurrentTile();
    });
    bindInstantTouchButton(document.getElementById("sm-btn-turn-left"), () => {
        turnPlayer("turn_left");
    });
    bindInstantTouchButton(document.getElementById("sm-btn-turn-right"), () => {
        turnPlayer("turn_right");
    });

    // จอยสติ๊กเดินแบบ RoV (360 องศา ลื่นไหล รองรับเดินตรงและเดินเฉียง + ทำงานเฉพาะโหมดคนตาดีมือถือ)
    const joyBase = document.getElementById("sm-joystick-base");
    const joyKnob = document.getElementById("sm-joystick-knob");
    if (joyBase && joyKnob) {
        let joyPointerId = null;
        let joyTimer = null;
        let joyActions = [];
        let joyDiagToggle = 0;

        const stopJoystick = () => {
            joyPointerId = null;
            joyActions = [];
            joyDiagToggle = 0;
            joyBase.classList.remove("active");
            joyKnob.style.transform = "translate3d(0px, 0px, 0px)";
            if (joyTimer) {
                clearInterval(joyTimer);
                joyTimer = null;
            }
        };
        activeTouchCleanupFns.add(stopJoystick);

        const resolveJoyActions = (nx, ny) => {
            // nx: ขวา(+)/ซ้าย(-), ny: ลง(+)/ขึ้น(-)
            const mag = Math.hypot(nx, ny);
            if (mag < 0.24) return [];
            const ax = Math.abs(nx);
            const ay = Math.abs(ny);
            // โซนเดินเฉียง (เมื่อแรงทั้งแกน X และ Y ใกล้เคียงกัน) -> สลับก้าวหน้า-ข้างลื่นเหมือน RoV
            if (ax > 0.42 && ay > 0.42 && Math.min(ax, ay) / Math.max(ax, ay) > 0.52) {
                const vAct = ny < 0 ? "forward" : "backward";
                const hAct = nx > 0 ? "strafe_right" : "strafe_left";
                return [vAct, hAct];
            }
            if (ay >= ax) {
                return [ny < 0 ? "forward" : "backward"];
            }
            return [nx > 0 ? "strafe_right" : "strafe_left"];
        };

        const fireJoyStep = () => {
            if (!joyActions.length) return;
            if (isAnyRoundLocked()) {
                stopJoystick();
                notifyRoundLockout();
                return;
            }
            const act = joyActions[joyDiagToggle % joyActions.length];
            joyDiagToggle++;
            stepMove(act);
        };

        const updateJoystickFromEvent = (e, triggerImmediate = false) => {
            const rect = joyBase.getBoundingClientRect();
            const cx = rect.left + rect.width * 0.5;
            const cy = rect.top + rect.height * 0.5;
            const maxR = Math.max(22, rect.width * 0.34);
            let dx = e.clientX - cx;
            let dy = e.clientY - cy;
            const dist = Math.hypot(dx, dy);
            if (dist > maxR) {
                dx = (dx / dist) * maxR;
                dy = (dy / dist) * maxR;
            }
            joyKnob.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0px)`;
            const nextActs = resolveJoyActions(dx / maxR, dy / maxR);
            const hadNone = joyActions.length === 0;
            joyActions = nextActs;

            if (joyActions.length > 0) {
                if ((triggerImmediate || hadNone) && !joyTimer) {
                    fireJoyStep();
                }
                if (!joyTimer) {
                    joyTimer = setInterval(fireJoyStep, 170);
                }
            } else if (joyTimer) {
                clearInterval(joyTimer);
                joyTimer = null;
            }
        };

        joyBase.addEventListener("pointerdown", (e) => {
            if (e.cancelable) e.preventDefault();
            ensureAudioContext();
            if (isAnyRoundLocked()) {
                notifyRoundLockout();
                return;
            }
            stopJoystick();
            joyPointerId = e.pointerId;
            try { joyBase.setPointerCapture(e.pointerId); } catch (err) {}
            joyBase.classList.add("active");
            vibrateHaptic(12);
            updateJoystickFromEvent(e, true);
        });

        joyBase.addEventListener("pointermove", (e) => {
            if (joyPointerId === null || e.pointerId !== joyPointerId) return;
            if (e.cancelable) e.preventDefault();
            updateJoystickFromEvent(e, false);
        });

        const onJoyEnd = (e) => {
            if (joyPointerId === null || !e || e.pointerId === joyPointerId) {
                stopJoystick();
            }
        };
        joyBase.addEventListener("pointerup", onJoyEnd);
        joyBase.addEventListener("pointercancel", onJoyEnd);
        joyBase.addEventListener("lostpointercapture", onJoyEnd);
    }

    // 6. แผงควบคุม Sighted Mobile 3 โซน — Zone 2 ซ้ายล่าง (รีโหลด, แทรคคน, แทรคไอเทม, เติมเลือด + สล็อตอาวุธ 1-6 แตะค้าง 600ms ทิ้งปืน)
    bindInstantTouchButton(document.getElementById("sm-btn-reload"), () => {
        triggerReloadWeapon();
    });
    bindInstantTouchButton(document.getElementById("sm-btn-track-person"), () => {
        openTrackPlayersMenu();
    });
    bindInstantTouchButton(document.getElementById("sm-btn-track-item"), () => {
        openTrackItemsMenu();
    });
    bindInstantTouchButton(document.getElementById("sm-btn-heal"), () => {
        useBloodBag();
    });

    for (let i = 1; i <= 6; i++) {
        const slotKey = String(i);
        const slotBtn = document.getElementById(`sm-slot-${slotKey}`);
        if (!slotBtn) continue;

        let holdTimer = null;
        let longPressTriggered = false;
        let pointerActive = false;
        let pointerDownTs = 0;

        const clearSlotHold = () => {
            if (holdTimer) {
                clearTimeout(holdTimer);
                holdTimer = null;
            }
            slotBtn.classList.remove("holding-drop");
            pointerActive = false;
        };
        activeTouchCleanupFns.add(clearSlotHold);

        slotBtn.addEventListener("pointerdown", (e) => {
            if (e.cancelable) e.preventDefault();
            ensureAudioContext();
            if (isAnyRoundLocked()) {
                notifyRoundLockout();
                return;
            }
            clearSlotHold();
            longPressTriggered = false;
            pointerActive = true;
            pointerDownTs = Date.now();
            slotBtn.classList.add("holding-drop");

            holdTimer = setTimeout(() => {
                holdTimer = null;
                longPressTriggered = true;
                pointerActive = false;
                slotBtn.classList.remove("holding-drop");
                vibrateHaptic(50);
                dropWeaponSlot(slotKey);
            }, 600);
        });

        slotBtn.addEventListener("pointerup", (e) => {
            if (e.cancelable) e.preventDefault();
            const wasActive = pointerActive;
            const wasLong = longPressTriggered;
            const elapsed = Date.now() - pointerDownTs;
            clearSlotHold();
            if (wasActive && !wasLong && elapsed < 550) {
                vibrateHaptic(18);
                selectWeaponSlot(slotKey);
            }
        });

        slotBtn.addEventListener("pointercancel", clearSlotHold);
        slotBtn.addEventListener("pointerleave", clearSlotHold);
        slotBtn.addEventListener("lostpointercapture", clearSlotHold);
        slotBtn.addEventListener("click", (e) => {
            if (e.detail === 0) {
                ensureAudioContext();
                selectWeaponSlot(slotKey);
            } else {
                e.preventDefault();
            }
        });
    }

    // 7. พื้นที่ลากนิ้วหันกล้องเล็งเป้าบนจอ 3D สำหรับโหมดคนตาดี (#sighted-touch-look-zone)
    // เปลี่ยนมุมมองกล้อง 3D ตามนิ้วลากแบบเรียลไทม์ 1:1 และหมุนทิศตัวละครอัตโนมัติทันทีที่ปัดครบระยะ!
    const lookZone = document.getElementById("sighted-touch-look-zone");
    if (lookZone) {
        let lookPointerId = null;
        let lastLookX = 0;
        let accumDx = 0;

        const resetLookOffset = () => {
            if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.setLookDragYawOffset === "function") {
                try { window.Tactical3DRenderer.setLookDragYawOffset(0); } catch (e) {}
            }
        };

        const endLook = () => {
            lookPointerId = null;
            accumDx = 0;
            resetLookOffset();
        };
        activeTouchCleanupFns.add(endLook);

        lookZone.addEventListener("pointerdown", (e) => {
            ensureAudioContext();
            if (isAnyRoundLocked()) {
                notifyRoundLockout();
                return;
            }
            lookPointerId = e.pointerId;
            try { lookZone.setPointerCapture(e.pointerId); } catch (err) {}
            lastLookX = e.clientX;
            accumDx = 0;
        });

        lookZone.addEventListener("pointermove", (e) => {
            if (lookPointerId === null || e.pointerId !== lookPointerId) return;
            if (isAnyRoundLocked()) {
                endLook();
                return;
            }
            const dx = e.clientX - lastLookX;
            lastLookX = e.clientX;
            accumDx += dx;

            const threshold = 44;
            if (accumDx >= threshold) {
                accumDx -= threshold;
                resetLookOffset();
                turnPlayer("turn_right");
            } else if (accumDx <= -threshold) {
                accumDx += threshold;
                resetLookOffset();
                turnPlayer("turn_left");
            } else if (window.Tactical3DRenderer && typeof window.Tactical3DRenderer.setLookDragYawOffset === "function") {
                // หมุนกล้องพรีวิวตามนิ้วลากแบบเรียลไทม์ 60 FPS ให้รู้สึกว่ามุมมองเปลี่ยนตามนิ้วทันที!
                const previewRad = Math.max(-0.65, Math.min(0.65, -accumDx * 0.015));
                try { window.Tactical3DRenderer.setLookDragYawOffset(previewRad); } catch (err) {}
            }
        });

        const onLookEnd = (e) => {
            if (lookPointerId === null || !e || e.pointerId === lookPointerId) {
                endLook();
            }
        };
        lookZone.addEventListener("pointerup", onLookEnd);
        lookZone.addEventListener("pointercancel", onLookEnd);
        lookZone.addEventListener("lostpointercapture", onLookEnd);
    }

    // 8. ป้องกันอาการปุ่มค้างเมื่อเปลี่ยนแท็บ / ล็อกหน้าจอ / หลุดโฟกัสหน้าต่าง
    window.addEventListener("blur", stopAllTouchAndAutoLoops);
    document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
            stopAllTouchAndAutoLoops();
        }
    });

    // 9. คืนโฟกัสเข้า #sr-focus-anchor อัตโนมัติในโหมดคอมพิวเตอร์เมื่อคลิกพื้นที่ว่าง (รองรับ NVDA Auto Focus Mode)
    document.addEventListener("click", (e) => {
        if (currentUIMode !== "desktop") return;
        if (isFirstTimeSetupOpen() || isVictoryModalOpen() || isChatFormOpen() || currentMode === "menu") return;
        const target = e.target;
        if (!target) return;
        const interactive = target.closest("button, a, input, textarea, select, [role='dialog'], #menu-container, #chat-form-container");
        if (!interactive) {
            setTimeout(() => focusGameStage(), 10);
        }
    });
}

// ==========================================
//  FIRST-TIME SETUP MODAL (Req 1 — Persistent in localStorage)
// ==========================================
let setupSelectedMode = "desktop";
const SETUP_MODE_ORDER = ["desktop", "blind_mobile", "sighted_mobile"];
const SETUP_MODE_LABELS = {
    desktop: "คอมพิวเตอร์ (คีย์บอร์ดมาตรฐาน)",
    blind_mobile: "มือถือโหมดคนตาบอด (เสียงนำทาง 3D)",
    sighted_mobile: "มือถือโหมดคนตาดี 3 มิติ (จอเต็ม 3 โซน)"
};

function getRecommendedDefaultMode() {
    try {
        const saved = localStorage.getItem("pk_ui_mode");
        if (saved && SETUP_MODE_ORDER.includes(saved)) {
            return saved;
        }
    } catch (e) {}
    const isTouchDevice = ("ontouchstart" in window) || (navigator.maxTouchPoints > 0) || (window.innerWidth <= 900);
    return isTouchDevice ? "sighted_mobile" : "desktop";
}

function shouldShowFirstTimeSetup() {
    if (_urlUsername && _urlRoomId) {
        return false;
    }
    try {
        return localStorage.getItem("pk_profile_configured") !== "1";
    } catch (e) {
        return false;
    }
}

function setSetupModalMode(mode, announceChoice = false) {
    if (!SETUP_MODE_ORDER.includes(mode)) mode = "desktop";
    setupSelectedMode = mode;

    const modal = document.getElementById("first-time-setup-modal");
    if (!modal) return;

    modal.querySelectorAll("input[name='setup-ui-mode']").forEach((radio) => {
        radio.checked = (radio.value === mode);
    });
    modal.querySelectorAll(".setup-mode-option[data-setup-mode]").forEach((opt) => {
        const isMatch = opt.getAttribute("data-setup-mode") === mode;
        opt.classList.toggle("selected", isMatch);
        opt.classList.toggle("active", isMatch);
    });
    if (announceChoice) {
        announceToPlayer(`เลือกโหมด: ${SETUP_MODE_LABELS[mode] || mode}`, false);
    }
}

function setSetupGuideExpanded(expanded, announce = false) {
    const toggleBtn = document.getElementById("setup-guide-toggle");
    const content = document.getElementById("setup-guide-content");
    const chevron = document.getElementById("setup-guide-chevron");
    const isOpen = Boolean(expanded);
    if (toggleBtn) toggleBtn.setAttribute("aria-expanded", isOpen ? "true" : "false");
    if (content) content.hidden = !isOpen;
    if (chevron) chevron.textContent = isOpen ? "▲ กดเพื่อย่อ" : "▼ กดเพื่อขยาย";
    if (announce) {
        announceToPlayer(isOpen ? "ขยายคู่มือและวิธีเล่นแล้ว เลื่อนลงเพื่ออ่านรายละเอียดได้" : "พับเก็บคู่มือและวิธีเล่นแล้ว", false);
    }
}
window.setSetupGuideExpanded = setSetupGuideExpanded;

function toggleSetupGuide() {
    const toggleBtn = document.getElementById("setup-guide-toggle");
    const currentlyOpen = Boolean(toggleBtn && toggleBtn.getAttribute("aria-expanded") === "true");
    setSetupGuideExpanded(!currentlyOpen, true);
}
window.toggleSetupGuide = toggleSetupGuide;

function showSetupGoogleStatus(msg, isError = false) {
    const el = document.getElementById("setup-google-status");
    if (!el) return;
    if (!msg) {
        el.style.display = "none";
        el.textContent = "";
        el.classList.remove("is-error", "is-success");
        return;
    }
    el.textContent = msg;
    el.classList.toggle("is-error", Boolean(isError));
    el.classList.toggle("is-success", !isError);
    el.style.display = "block";
}

function renderSetupGoogleAccountUI() {
    const gUser = window.GOOGLE_USER || null;
    const signedInCard = document.getElementById("setup-google-signed-in");
    const loginBtn = document.getElementById("setup-google-login-btn");
    const nameEl = document.getElementById("setup-google-name");
    const emailEl = document.getElementById("setup-google-email");
    const hqGoogleBtn = document.getElementById("hq-google-btn");

    if (gUser && (gUser.name || gUser.email)) {
        if (signedInCard) signedInCard.style.display = "flex";
        if (loginBtn) loginBtn.style.display = "none";
        if (nameEl) nameEl.textContent = `เข้าสู่ระบบด้วย Google: ${gUser.name || gUser.soldier_name || ""}`;
        if (emailEl) emailEl.textContent = gUser.email || "";
        if (hqGoogleBtn) hqGoogleBtn.textContent = `✓ Google: ${gUser.name || gUser.soldier_name || "บัญชี"}`;
    } else {
        if (signedInCard) signedInCard.style.display = "none";
        if (loginBtn) loginBtn.style.display = "inline-flex";
        if (hqGoogleBtn) hqGoogleBtn.textContent = "เข้าสู่ระบบด้วย Google";
    }
}

function startGoogleSignIn() {
    const modal = document.getElementById("first-time-setup-modal");
    let chosenMode = setupSelectedMode || getRecommendedDefaultMode();
    if (modal) {
        const checkedRadio = modal.querySelector("input[name='setup-ui-mode']:checked");
        if (checkedRadio && SETUP_MODE_ORDER.includes(checkedRadio.value)) {
            chosenMode = checkedRadio.value;
        }
    }
    if (!window.GOOGLE_OAUTH_CONFIGURED) {
        const msg = "ยังไม่ได้ตั้งค่า Google OAuth (GOOGLE_CLIENT_ID และ GOOGLE_CLIENT_SECRET ในไฟล์ .env) — สามารถกรอกชื่อทหารด้านล่างเพื่อเข้าเล่นได้ทันทีครับ";
        showSetupGoogleStatus(msg, true);
        playSFXPanned("error_beep.ogg", 0, 0.75);
        announceToPlayer(msg, false);
        return;
    }
    const targetUrl = getAppUrl(`/auth/google?ui_mode=${encodeURIComponent(chosenMode)}&next=${encodeURIComponent("/")}`);
    window.location.href = targetUrl;
}
window.startGoogleSignIn = startGoogleSignIn;

async function logoutGoogleAccount() {
    try {
        await fetch(getAppUrl("/auth/google/logout"), {
            method: "POST",
            headers: { "Accept": "application/json" }
        });
    } catch (e) {}
    window.GOOGLE_USER = null;
    renderSetupGoogleAccountUI();
    showSetupGoogleStatus("ออกจากบัญชี Google แล้ว สามารถเลือกบัญชีอื่นหรือกรอกชื่อทหารเองได้", false);
    announceToPlayer("ออกจากบัญชี Google แล้ว", false);
}
window.logoutGoogleAccount = logoutGoogleAccount;

function handleGoogleAuthReturnParams() {
    try {
        const params = new URLSearchParams(window.location.search);
        const loggedIn = params.get("google_logged_in");
        const authErr = params.get("google_auth_error");
        let handled = false;

        if (loggedIn === "1" && window.GOOGLE_USER) {
            handled = true;
            const gName = (window.GOOGLE_USER.soldier_name || window.GOOGLE_USER.name || "").trim().slice(0, 24);
            const gMode = window.GOOGLE_USER.ui_mode;
            if (gName) {
                try { localStorage.setItem("pk_soldier_name", gName); } catch (e) {}
            }
            if (gMode && SETUP_MODE_ORDER.includes(gMode)) {
                try { localStorage.setItem("pk_ui_mode", gMode); } catch (e) {}
            }
            openFirstTimeSetupModal({ expandGuide: false });
            showSetupGoogleStatus(`✓ เข้าสู่ระบบด้วย Google (${window.GOOGLE_USER.name || gName}) เรียบร้อยแล้ว ตรวจสอบชื่อทหารและโหมด แล้วกดบันทึกเพื่อเข้าสู่สมรภูมิ`, false);
            announceToPlayer(`เข้าสู่ระบบด้วย Google สำเร็จ ชื่อทหาร ${gName} กดยืนยันเพื่อเข้าสู่สมรภูมิ`, false);
        } else if (authErr) {
            handled = true;
            const errMap = {
                not_configured: "ยังไม่ได้ตั้งค่า Google OAuth (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET ในไฟล์ .env) — สามารถกรอกชื่อทหารเพื่อเข้าเล่นได้ทันที",
                cancelled: "ยกเลิกการเข้าสู่ระบบด้วย Google แล้ว",
                invalid_state: "เซสชันการเข้าสู่ระบบ Google หมดอายุ กรุณาลองกดเข้าสู่ระบบใหม่อีกครั้ง",
                token_failed: "ไม่สามารถยืนยันโทเคนจาก Google ได้ กรุณาลองใหม่อีกครั้ง",
                profile_failed: "ไม่สามารถดึงข้อมูลโปรไฟล์จาก Google ได้ กรุณาลองใหม่อีกครั้ง",
                network_error: "เชื่อมต่อ Google ไม่สำเร็จ กรุณาตรวจสอบอินเทอร์เน็ตแล้วลองใหม่"
            };
            const msg = errMap[authErr] || "ไม่สามารถเข้าสู่ระบบด้วย Google ได้ในขณะนี้";
            openFirstTimeSetupModal({ expandGuide: false });
            showSetupGoogleStatus(msg, true);
            announceToPlayer(msg, false);
        }

        if (handled && window.history && typeof window.history.replaceState === "function") {
            params.delete("google_logged_in");
            params.delete("google_auth_error");
            const qs = params.toString();
            const cleanUrl = window.location.pathname + (qs ? `?${qs}` : "") + window.location.hash;
            window.history.replaceState({}, document.title, cleanUrl);
        }
        return handled;
    } catch (e) {
        return false;
    }
}

function openFirstTimeSetupModal(options = {}) {
    const modal = document.getElementById("first-time-setup-modal");
    if (!modal) return;
    stopAllTouchAndAutoLoops();

    const expandGuide = Boolean(options && options.expandGuide);
    setSetupGuideExpanded(expandGuide, false);
    renderSetupGoogleAccountUI();
    showSetupGoogleStatus("");

    const nameInput = document.getElementById("setup-name-input");
    const errEl = document.getElementById("setup-name-error");
    if (errEl) {
        errEl.style.display = "none";
        errEl.textContent = "";
    }
    if (nameInput) {
        let initialName = "";
        try {
            const saved = localStorage.getItem("pk_soldier_name");
            if (saved && saved.trim()) initialName = saved.trim();
        } catch (e) {}
        if (!initialName && window.GOOGLE_USER && (window.GOOGLE_USER.soldier_name || window.GOOGLE_USER.name)) {
            initialName = String(window.GOOGLE_USER.soldier_name || window.GOOGLE_USER.name).trim();
        }
        if (!initialName && window.MY_USERNAME && window.MY_USERNAME !== "ทหาร" && !String(window.MY_USERNAME).startsWith("ทหาร_")) {
            initialName = String(window.MY_USERNAME).trim();
        }
        nameInput.value = initialName.slice(0, 24);
    }

    let savedMode = null;
    try { savedMode = localStorage.getItem("pk_ui_mode"); } catch (e) {}
    const preferredMode = (savedMode && SETUP_MODE_ORDER.includes(savedMode))
        ? savedMode
        : ((window.GOOGLE_USER && SETUP_MODE_ORDER.includes(window.GOOGLE_USER.ui_mode))
            ? window.GOOGLE_USER.ui_mode
            : getRecommendedDefaultMode());
    setSetupModalMode(preferredMode, false);
    modal.style.display = "flex";
    modal.setAttribute("aria-hidden", "false");

    setTimeout(() => {
        if (expandGuide) {
            const guideBtn = document.getElementById("setup-guide-toggle");
            if (guideBtn) {
                try { guideBtn.focus(); } catch (e) {}
                return;
            }
        }
        if (nameInput) {
            try { nameInput.focus(); } catch (e) {}
        }
    }, 40);
    announceToPlayer(
        expandGuide
            ? "เปิดคู่มือและวิธีเล่นแล้ว เลื่อนอ่านรายละเอียด หรือกด Escape เพื่อกลับเข้าสู่เกม"
            : "ตั้งค่าเริ่มต้นก่อนเข้าสู่สมรภูมิ มีปุ่มกลับสู่ชุมชน ปุ่มคู่มือและวิธีเล่น กรุณาระบุชื่อทหาร เลือกโหมดการเล่น แล้วกด Enter เพื่อยืนยัน",
        false
    );
}
window.openFirstTimeSetupModal = openFirstTimeSetupModal;

async function confirmFirstTimeSetup() {
    const modal = document.getElementById("first-time-setup-modal");
    const nameInput = document.getElementById("setup-name-input");
    const errEl = document.getElementById("setup-name-error");
    const confirmBtn = document.getElementById("setup-confirm-btn");

    const cleanName = nameInput ? nameInput.value.trim().slice(0, 24) : "";
    if (!cleanName) {
        const msg = "กรุณาระบุชื่อทหารของคุณก่อนเข้าสู่สมรภูมิ";
        if (errEl) {
            errEl.textContent = msg;
            errEl.style.display = "block";
        }
        playSFXPanned("error_beep.ogg", 0, 0.8);
        announceToPlayer(msg, false);
        if (nameInput) {
            try { nameInput.focus(); } catch (e) {}
        }
        return;
    }

    if (errEl) {
        errEl.style.display = "none";
        errEl.textContent = "";
    }

    // ตรวจสอบค่าโหมดจาก radio input ที่ถูกเลือกอยู่จริง
    if (modal) {
        const checkedRadio = modal.querySelector("input[name='setup-ui-mode']:checked");
        if (checkedRadio && SETUP_MODE_ORDER.includes(checkedRadio.value)) {
            setupSelectedMode = checkedRadio.value;
        }
    }
    const chosenMode = SETUP_MODE_ORDER.includes(setupSelectedMode) ? setupSelectedMode : "desktop";
    const oldName = getCurrentUsername();

    if (confirmBtn) confirmBtn.disabled = true;

    let finalName = cleanName;
    let finalMode = chosenMode;
    try {
        const resp = await fetch(getAppUrl("/api/submit_identity"), {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                old_username: oldName,
                username: cleanName,
                ui_mode: chosenMode
            })
        });
        let data = null;
        try { data = await resp.json(); } catch (e) {}
        if (!resp.ok || (data && data.status === "error")) {
            const errMsg = (data && data.msg) || "ชื่อทหารไม่ถูกต้อง กรุณาระบุชื่อใหม่อีกครั้ง";
            if (errEl) {
                errEl.textContent = errMsg;
                errEl.style.display = "block";
            }
            playSFXPanned("error_beep.ogg", 0, 0.8);
            announceToPlayer(errMsg, false);
            if (nameInput) {
                try { nameInput.focus(); } catch (e) {}
            }
            return;
        }
        if (data && data.username) finalName = String(data.username).trim().slice(0, 24);
        if (data && data.ui_mode && SETUP_MODE_ORDER.includes(data.ui_mode)) finalMode = data.ui_mode;
    } catch (e) {
        console.warn("submit_identity failed during first-time setup:", e);
    } finally {
        if (confirmBtn) confirmBtn.disabled = false;
    }

    try {
        localStorage.setItem("pk_soldier_name", finalName);
        localStorage.setItem("pk_ui_mode", finalMode);
        localStorage.setItem("pk_profile_configured", "1");
    } catch (e) {}

    playerState.username = finalName;
    currentUsername = finalName;
    window.MY_USERNAME = finalName;
    updateSocketQuery();

    if (modal) {
        modal.style.display = "none";
        modal.setAttribute("aria-hidden", "true");
    }

    setUIMode(finalMode, false);
    syncSocketRoomNow();
    updateHUD();
    drawRadarCanvas();
    playSFXPanned("online.ogg", 0, 0.9);
    focusGameStage();
    announceToPlayer(`บันทึกโปรไฟล์ทหาร ${finalName} (${SETUP_MODE_LABELS[finalMode]}) เรียบร้อย พร้อมเข้าสู่สมรภูมิ!`, false);
}
window.confirmFirstTimeSetup = confirmFirstTimeSetup;

function handleFirstTimeSetupKeydown(e) {
    const key = e.key;
    const code = e.code;
    const target = e.target;
    const tag = target && target.tagName ? target.tagName.toUpperCase() : "";
    const isNameInput = Boolean(target && target.id === "setup-name-input");
    const isModeRadio = Boolean(target && target.name === "setup-ui-mode");
    const isConfirmBtn = Boolean(target && target.id === "setup-confirm-btn");
    const isInteractiveNonSubmit = Boolean(
        target &&
        !isConfirmBtn &&
        (tag === "A" || tag === "BUTTON" || (target.closest && target.closest("a, button") && !target.closest("#setup-confirm-btn")))
    );

    if (key === "Escape") {
        let alreadyConfigured = false;
        try { alreadyConfigured = localStorage.getItem("pk_profile_configured") === "1"; } catch (err) {}
        if (alreadyConfigured) {
            e.preventDefault();
            const modal = document.getElementById("first-time-setup-modal");
            if (modal) {
                modal.style.display = "none";
                modal.setAttribute("aria-hidden", "true");
            }
            focusGameStage();
            announceToPlayer("ปิดหน้าต่างตั้งค่าและคู่มือแล้ว", false);
        }
        return;
    }

    if (key === "Enter" || code === "Enter" || code === "NumpadEnter") {
        // ปล่อยให้ลิงก์และปุ่มอื่น (กลับสู่ชุมชน / คู่มือและวิธีเล่น / เข้าสู่ระบบด้วย Google) ทำงานตามปกติ
        if (isInteractiveNonSubmit) {
            return;
        }
        if (isNameInput || isModeRadio || isConfirmBtn) {
            e.preventDefault();
            confirmFirstTimeSetup();
            return;
        }
    }

    if (isModeRadio && (key === "ArrowDown" || key === "ArrowRight" || key === "ArrowUp" || key === "ArrowLeft")) {
        e.preventDefault();
        let idx = SETUP_MODE_ORDER.indexOf(setupSelectedMode);
        if (idx === -1) idx = 0;
        const delta = (key === "ArrowDown" || key === "ArrowRight") ? 1 : -1;
        const nextMode = SETUP_MODE_ORDER[(idx + delta + SETUP_MODE_ORDER.length) % SETUP_MODE_ORDER.length];
        setSetupModalMode(nextMode, true);
        const targetRadio = document.querySelector(`input[name='setup-ui-mode'][value='${nextMode}']`);
        if (targetRadio) {
            try { targetRadio.focus(); } catch (err) {}
        }
        return;
    }
}

function initFirstTimeSetupModal() {
    const modal = document.getElementById("first-time-setup-modal");
    if (!modal) return;

    const guideToggleBtn = document.getElementById("setup-guide-toggle");
    if (guideToggleBtn) {
        guideToggleBtn.addEventListener("click", (e) => {
            e.preventDefault();
            toggleSetupGuide();
        });
    }

    const googleLoginBtn = document.getElementById("setup-google-login-btn");
    if (googleLoginBtn) {
        googleLoginBtn.addEventListener("click", (e) => {
            e.preventDefault();
            startGoogleSignIn();
        });
    }

    renderSetupGoogleAccountUI();

    modal.querySelectorAll("input[name='setup-ui-mode']").forEach((radio) => {
        radio.addEventListener("change", () => {
            if (radio.checked) {
                setSetupModalMode(radio.value, true);
            }
        });
    });

    modal.querySelectorAll(".setup-mode-option[data-setup-mode]").forEach((opt) => {
        opt.addEventListener("click", () => {
            const m = opt.getAttribute("data-setup-mode");
            if (m) setSetupModalMode(m, false);
        });
    });

    const confirmBtn = document.getElementById("setup-confirm-btn");
    if (confirmBtn) {
        confirmBtn.addEventListener("click", (e) => {
            e.preventDefault();
            confirmFirstTimeSetup();
        });
    }
}

async function applySavedProfileOnStartup() {
    let savedMode = null;
    let savedName = "";
    try {
        savedMode = localStorage.getItem("pk_ui_mode");
        savedName = (localStorage.getItem("pk_soldier_name") || "").trim().slice(0, 24);
    } catch (e) {}

    const initialMode = (savedMode && SETUP_MODE_ORDER.includes(savedMode))
        ? savedMode
        : getRecommendedDefaultMode();
    setUIMode(initialMode, false);

    if (!_urlUsername && savedName && localStorage.getItem("pk_profile_configured") === "1") {
        const oldName = window.MY_USERNAME || "";
        playerState.username = savedName;
        currentUsername = savedName;
        window.MY_USERNAME = savedName;
        updateSocketQuery();
        if (oldName && oldName !== savedName) {
            try {
                await fetch(getAppUrl("/api/submit_identity"), {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        old_username: oldName,
                        username: savedName,
                        ui_mode: initialMode
                    })
                });
            } catch (e) {}
        }
    }
}

// ==========================================
//  GAMEPAD / CONTROLLER SUPPORT (Xbox / PS / Switch / Bluetooth Mobile Gamepad)
//  - ใช้ได้ทั้งโหมดคนตาดีบนมือถือ คอมพิวเตอร์ และคนตาบอด
//  - ก้านซ้าย/D-Pad: เดิน | ก้านขวา: หันซ้าย-ขวา | R2/R1: ยิง | X: รีโหลด | B: ถุงเลือด | A: Enter/โต้ตอบ | Y/L1: สลับอาวุธ | L2: เช็คระยะ D | Select: แทรคคน | Start: เมนู
// ==========================================
function cycleOccupiedWeaponSlot(step = 1) {
    if (!playerState || !playerState.slots) return;
    const keys = ["1", "2", "3", "4", "5", "6"].filter((k) => {
        const s = playerState.slots[k];
        return s && !s.empty;
    });
    if (keys.length === 0) return;
    const cur = String(playerState.current_slot || "1");
    let idx = keys.indexOf(cur);
    if (idx < 0) idx = 0;
    const nextIdx = (idx + step + keys.length) % keys.length;
    blindSelectSlot(keys[nextIdx]);
}

function initGamepadController() {
    if (typeof navigator === "undefined" || typeof navigator.getGamepads !== "function") return;

    const gpState = {
        rafId: null,
        connectedCount: 0,
        prevButtons: {},
        lastMoveTs: 0,
        lastTurnTs: 0,
        lastMenuNavTs: 0,
        fireHeld: false,
    };

    const updateBadge = (connected) => {
        const badge = document.getElementById("gamepad-status-badge");
        if (badge) {
            badge.style.display = connected ? "inline-flex" : "none";
        }
    };

    const getActivePad = () => {
        try {
            const pads = navigator.getGamepads ? navigator.getGamepads() : [];
            if (!pads) return null;
            for (let i = 0; i < pads.length; i++) {
                if (pads[i] && pads[i].connected) return pads[i];
            }
        } catch (e) {}
        return null;
    };

    const isBtnPressed = (pad, idx, threshold = 0.4) => {
        if (!pad || !pad.buttons || idx >= pad.buttons.length) return false;
        const b = pad.buttons[idx];
        if (!b) return false;
        return Boolean(b.pressed || (typeof b.value === "number" && b.value > threshold));
    };

    const justPressed = (pad, idx, threshold = 0.4) => {
        const cur = isBtnPressed(pad, idx, threshold);
        const key = `${pad.index}:${idx}`;
        const prev = Boolean(gpState.prevButtons[key]);
        gpState.prevButtons[key] = cur;
        return cur && !prev;
    };

    const stopGamepadFire = () => {
        if (!gpState.fireHeld) return;
        gpState.fireHeld = false;
        spaceHeld = false;
        stopAutoFireLoop();
    };

    const sendSyntheticMenuKey = (keyName) => {
        if (typeof handleMenuKeydown !== "function") return;
        handleMenuKeydown({
            key: keyName,
            code: keyName,
            keyCode: keyName === "ArrowUp" ? 38 : (keyName === "ArrowDown" ? 40 : (keyName === "Enter" ? 13 : 27)),
            preventDefault() {},
            stopPropagation() {},
        });
    };

    const pollLoop = () => {
        const pad = getActivePad();
        if (!pad) {
            stopGamepadFire();
            gpState.rafId = null;
            gpState.connectedCount = 0;
            updateBadge(false);
            return;
        }

        const now = performance.now();
        const axes = pad.axes || [];
        const lx = Number(axes[0] || 0);
        const ly = Number(axes[1] || 0);
        const rx = Number(axes[2] || 0);

        const dpadUp = isBtnPressed(pad, 12);
        const dpadDown = isBtnPressed(pad, 13);
        const dpadLeft = isBtnPressed(pad, 14);
        const dpadRight = isBtnPressed(pad, 15);

        const btnA = justPressed(pad, 0);
        const btnB = justPressed(pad, 1);
        const btnX = justPressed(pad, 2);
        const btnY = justPressed(pad, 3);
        const btnL1 = justPressed(pad, 4);
        const btnR1Pressed = isBtnPressed(pad, 5);
        const btnR1Just = justPressed(pad, 5);
        const btnL2 = justPressed(pad, 6, 0.35);
        const btnR2Pressed = isBtnPressed(pad, 7, 0.35);
        const btnSelect = justPressed(pad, 8);
        const btnStart = justPressed(pad, 9);
        const btnL3 = justPressed(pad, 10);
        const btnR3 = justPressed(pad, 11);

        // หากหน้าต่างตั้งค่าเริ่มต้นหรือแชทเปิดอยู่ หยุดยิงค้างและไม่สั่งเดิน
        if (isFirstTimeSetupOpen() || isChatFormOpen() || currentMode === "chat") {
            stopGamepadFire();
            gpState.rafId = requestAnimationFrame(pollLoop);
            return;
        }

        // 1. กรณีกำลังเปิดเมนู (Menu Mode)
        if (currentMode === "menu") {
            stopGamepadFire();
            if ((dpadUp || ly < -0.5) && now - gpState.lastMenuNavTs >= 210) {
                gpState.lastMenuNavTs = now;
                ensureAudioContext();
                sendSyntheticMenuKey("ArrowUp");
            } else if ((dpadDown || ly > 0.5) && now - gpState.lastMenuNavTs >= 210) {
                gpState.lastMenuNavTs = now;
                ensureAudioContext();
                sendSyntheticMenuKey("ArrowDown");
            }
            if (btnA) {
                ensureAudioContext();
                sendSyntheticMenuKey("Enter");
            } else if (btnB || btnStart) {
                ensureAudioContext();
                sendSyntheticMenuKey("Escape");
            }
            gpState.rafId = requestAnimationFrame(pollLoop);
            return;
        }

        // 2. กรณีอยู่ในโหมดผู้ชม (Spectator Mode)
        if (playerState && playerState.is_spectator) {
            stopGamepadFire();
            let pdx = 0, pdy = 0;
            if (dpadUp || ly < -0.42) pdy = 1;
            else if (dpadDown || ly > 0.42) pdy = -1;
            if (dpadLeft || lx < -0.42) pdx = -1;
            else if (dpadRight || lx > 0.42) pdx = 1;
            if ((pdx !== 0 || pdy !== 0) && now - gpState.lastMoveTs >= 170) {
                gpState.lastMoveTs = now;
                ensureAudioContext();
                if (typeof window.spectatorPanMove === "function") window.spectatorPanMove(pdx, pdy);
            }
            if ((rx < -0.55 || btnL1) && now - gpState.lastTurnTs >= 240) {
                gpState.lastTurnTs = now;
                if (typeof window.spectatorTurnView === "function") window.spectatorTurnView(-90);
            } else if ((rx > 0.55 || btnR1Just) && now - gpState.lastTurnTs >= 240) {
                gpState.lastTurnTs = now;
                if (typeof window.spectatorTurnView === "function") window.spectatorTurnView(90);
            }
            if (btnA && typeof window.spectatorJumpToLastAction === "function") window.spectatorJumpToLastAction();
            if (btnY && typeof window.spectatorCycleCameraView === "function") window.spectatorCycleCameraView();
            if (btnX && typeof window.toggleSpectatorCasterMute === "function") window.toggleSpectatorCasterMute();
            if (btnStart && typeof window.openSpectatorMenu === "function") window.openSpectatorMenu();
            gpState.rafId = requestAnimationFrame(pollLoop);
            return;
        }

        // 3. โหมดเล่นจริง (Gameplay Mode)
        // 3.1 การเดิน (Left Stick / D-Pad)
        let moveDir = null;
        if (dpadUp) moveDir = "forward";
        else if (dpadDown) moveDir = "backward";
        else if (dpadLeft) moveDir = "strafe_left";
        else if (dpadRight) moveDir = "strafe_right";
        else if (Math.abs(lx) > 0.38 || Math.abs(ly) > 0.38) {
            if (Math.abs(ly) >= Math.abs(lx)) {
                moveDir = ly < 0 ? "forward" : "backward";
            } else {
                moveDir = lx < 0 ? "strafe_left" : "strafe_right";
            }
        }
        if (moveDir && now - gpState.lastMoveTs >= 210) {
            gpState.lastMoveTs = now;
            blindAct(moveDir);
        }

        // 3.2 การหันมุมมอง (Right Stick X)
        if (Math.abs(rx) > 0.55 && now - gpState.lastTurnTs >= 260) {
            gpState.lastTurnTs = now;
            blindAct(rx < 0 ? "turn_left" : "turn_right");
        }

        // 3.3 การยิงแบบกดค้างได้ (R2 หรือ R1)
        const wantFire = btnR2Pressed || btnR1Pressed;
        if (wantFire) {
            if (!gpState.fireHeld) {
                ensureAudioContext();
                if (isAnyRoundLocked()) {
                    notifyRoundLockout();
                } else {
                    gpState.fireHeld = true;
                    spaceHeld = true;
                    triggerFire(false);
                    startAutoFireLoop();
                }
            }
        } else if (gpState.fireHeld) {
            stopGamepadFire();
        }

        // 3.4 ปุ่มคำสั่งยุทธวิธี (Edge-triggered)
        if (btnA) blindAct("smart_action");
        if (btnB) blindAct("blood_bag");
        if (btnX) blindAct("reload");
        if (btnY) cycleOccupiedWeaponSlot(1);
        if (btnL1) cycleOccupiedWeaponSlot(-1);
        if (btnL2) blindAct("check_dist");
        if (btnSelect) blindQuickCycleTrack("player");
        if (btnStart && typeof window.openOperationsMainMenu === "function") window.openOperationsMainMenu();
        if (btnL3) blindQuickCycleTrack("item");
        if (btnR3 && typeof handleKeyBAction === "function") handleKeyBAction();

        gpState.rafId = requestAnimationFrame(pollLoop);
    };

    const startPolling = (announceConnect = false) => {
        const pad = getActivePad();
        if (!pad) return;
        updateBadge(true);
        if (announceConnect) {
            ensureAudioContext();
            announceToPlayer("เชื่อมต่อจอยเกมแล้ว! ก้านซ้ายเดิน, ก้านขวาหัน, R2 ยิง, X รีโหลด, B ถุงเลือด, A โต้ตอบ/Enter, Y สลับอาวุธ", false);
        }
        if (!gpState.rafId) {
            gpState.rafId = requestAnimationFrame(pollLoop);
        }
    };

    window.addEventListener("gamepadconnected", () => {
        gpState.connectedCount += 1;
        startPolling(true);
    });
    window.addEventListener("gamepaddisconnected", () => {
        if (!getActivePad()) {
            stopGamepadFire();
            updateBadge(false);
            announceToPlayer("ตัดการเชื่อมต่อจอยเกมแล้ว", false);
        }
    });

    // กรณีต่อจอยเกมค้างไว้ก่อนเปิดหน้าเว็บ ให้เริ่มทำงานทันที
    if (getActivePad()) {
        startPolling(false);
    }
}

window.addEventListener("DOMContentLoaded", async () => {
    initMobileTouchSystems();
    initGamepadController();
    initFirstTimeSetupModal();

    const handledGoogleReturn = handleGoogleAuthReturnParams();
    if (handledGoogleReturn) {
        setUIMode(getRecommendedDefaultMode(), false);
        initGameWorld();
    } else if (shouldShowFirstTimeSetup()) {
        setUIMode(getRecommendedDefaultMode(), false);
        openFirstTimeSetupModal({ expandGuide: false });
        initGameWorld();
    } else {
        await applySavedProfileOnStartup();
        await initGameWorld();
        focusGameStage();
    }

    // ส่ง Heartbeat รักษาการเชื่อมต่อ ซ่อมแซมการเข้าห้อง และซิงค์สถานะ waiting/playing ทุกๆ 2.5 วินาที
    setInterval(() => {
        if (typeof socket !== "undefined" && socket.connected) {
            socket.emit("heartbeat", {
                room_id: currentRoomId,
                username: getCurrentUsername(),
                room_status: currentRoomStatus
            });
        }
    }, 2500);

    // ซิงค์เสียงฝูงผึ้ง 3 มิติที่จุดผู้เล่นหมดสติทุกๆ 500 มิลลิวินาที (หยุดอัตโนมัติทันทีเมื่อฟื้น/จบรอบ/ออกจากห้อง)
    setInterval(() => {
        try { syncDownedBeeSwarms(); } catch (e) {}
    }, 500);
});

window.addEventListener("beforeunload", () => {
    try { stopAllDownedBeeLoops(true); } catch (e) {}
    try { clearHQRadioQueue(); } catch (e) {}
});
