/**
 *  PK GAMES - AAA 3D TACTICAL SHOOTER ENGINE (Three.js WebGL PBR + ACES Filmic)
 * - Procedural PBR Textures & Bump Maps (Concrete, Craggy Rock, Sand, Forest Moss, Diamond Plate, Brushed Gunmetal)
 * - ACES Filmic Tone Mapping + Dynamic Moonlight Shadows + Floodlight Towers + Night Halo
 * - Real-time Vertex-Displaced Ocean Waves with Specular Moonlight Reflection
 * - First-Person (FPS) Gloved Hands & Detailed 3D Weapons (Red-Dot/Sniper Optics, Tactical Laser, Ejecting Brass Shell Casings, Muzzle Smoke)
 * - Third-Person (TPS) & Multiplayer 3D Spec-Ops Soldiers (NVG Goggles, Plate Carrier, Rucksack, Knee Pads, Breathing & Walk Cycle)
 * - Optional External .glb / .gltf 3D Asset Pipeline via THREE.GLTFLoader
 */
(function () {
    "use strict";

    const TILE_SIZE = 4.0; // 1 ก้าวในเกม = 4.0 เมตรในโลก 3 มิติ

    function gridToWorld(gx, gy) {
        return {
            x: (gx - 50) * TILE_SIZE,
            z: (50 - gy) * TILE_SIZE
        };
    }

    function gameAngleToRad(deg) {
        // ในเกม: 0 = เหนือ (-Z), 90 = ตะวันออก (+X), 180 = ใต้ (+Z), 270 = ตะวันตก (-X)
        return -((parseFloat(deg) || 0) * Math.PI) / 180.0;
    }

    function lerpAngleRad(current, target, t) {
        let diff = target - current;
        while (diff < -Math.PI) diff += Math.PI * 2;
        while (diff > Math.PI) diff -= Math.PI * 2;
        return current + diff * Math.min(1.0, t);
    }

    // =========================================================================
    // =========================================================================
    //  HIGH-DEF 512x512 PROCEDURAL PBR TEXTURE, BUMP & ROUGHNESS FACTORY
    // =========================================================================
    const PBRTextureFactory = {
        cache: {},
        maxAnisotropy: 8,

        setRenderer: function (renderer) {
            if (renderer && renderer.capabilities && typeof renderer.capabilities.getMaxAnisotropy === "function") {
                this.maxAnisotropy = Math.min(16, Math.max(4, renderer.capabilities.getMaxAnisotropy()));
            }
        },

        get: function (type) {
            if (this.cache[type]) return this.cache[type];
            const size = 512;
            const diffCanvas = document.createElement("canvas");
            diffCanvas.width = size;
            diffCanvas.height = size;
            const dCtx = diffCanvas.getContext("2d");

            const bumpCanvas = document.createElement("canvas");
            bumpCanvas.width = size;
            bumpCanvas.height = size;
            const bCtx = bumpCanvas.getContext("2d");

            let seed = type.split("").reduce((a, c) => a + c.charCodeAt(0) * 31, 1337);
            const rand = () => {
                seed = (seed * 1664525 + 1013904223) >>> 0;
                return (seed & 0xfffffff) / 0xfffffff;
            };

            if (type === "concrete") {
                // กำแพงบังเกอร์คอนกรีตเสริมเหล็กสมจริง: รอยผุกร่อน คราบน้ำฝน ตะไคร่ตีนกำแพง และร่องแผ่นปูน
                const baseGrad = dCtx.createLinearGradient(0, 0, 0, size);
                baseGrad.addColorStop(0, "#646d78");
                baseGrad.addColorStop(0.7, "#525b66");
                baseGrad.addColorStop(1, "#37413c"); // คราบความชื้นและตะไคร่ด้านล่าง
                dCtx.fillStyle = baseGrad;
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#808080";
                bCtx.fillRect(0, 0, size, size);

                // เม็ดปูนละเอียดและคราบหยาบแบบหลายสเกล
                for (let i = 0; i < 11000; i++) {
                    const x = Math.floor(rand() * size);
                    const y = Math.floor(rand() * size);
                    const s = rand() < 0.75 ? 2 : 4;
                    const v = Math.floor(68 + rand() * 52);
                    dCtx.fillStyle = `rgba(${v},${v + 2},${v + 4},0.48)`;
                    dCtx.fillRect(x, y, s, s);
                    const bv = Math.floor(85 + rand() * 90);
                    bCtx.fillStyle = `rgb(${bv},${bv},${bv})`;
                    bCtx.fillRect(x, y, s, s);
                }
                // คราบน้ำฝนไหลลงแนวตั้ง
                for (let i = 0; i < 38; i++) {
                    const sx = rand() * size;
                    const sw = 3 + rand() * 14;
                    const sh = 60 + rand() * 240;
                    const sy = rand() * (size * 0.4);
                    const wg = dCtx.createLinearGradient(sx, sy, sx, sy + sh);
                    wg.addColorStop(0, "rgba(25, 32, 38, 0.28)");
                    wg.addColorStop(1, "rgba(25, 32, 38, 0.0)");
                    dCtx.fillStyle = wg;
                    dCtx.fillRect(sx, sy, sw, sh);
                }
                // ร่องรอยต่อแผ่นคอนกรีต + ขอบไฮไลท์ + หมุดยึดเหล็ก
                [128, 256, 384].forEach((y) => {
                    dCtx.strokeStyle = "rgba(24, 30, 38, 0.82)";
                    dCtx.lineWidth = 4;
                    dCtx.beginPath(); dCtx.moveTo(0, y); dCtx.lineTo(size, y); dCtx.stroke();
                    dCtx.strokeStyle = "rgba(180, 190, 200, 0.22)";
                    dCtx.lineWidth = 2;
                    dCtx.beginPath(); dCtx.moveTo(0, y + 3); dCtx.lineTo(size, y + 3); dCtx.stroke();

                    bCtx.strokeStyle = "#181818";
                    bCtx.lineWidth = 5;
                    bCtx.beginPath(); bCtx.moveTo(0, y); bCtx.lineTo(size, y); bCtx.stroke();
                });
                [24, 488].forEach((x) => {
                    [64, 192, 320, 448].forEach((y) => {
                        dCtx.fillStyle = "#262f3b";
                        dCtx.beginPath(); dCtx.arc(x, y, 6, 0, Math.PI * 2); dCtx.fill();
                        bCtx.fillStyle = "#101010";
                        bCtx.beginPath(); bCtx.arc(x, y, 6, 0, Math.PI * 2); bCtx.fill();
                    });
                });
            } else if (type === "rock") {
                // หน้าผาหินภูเขาธรรมชาติ: ชั้นหินแกรนิต/บะซอลต์ รอยแยก และตะไคร่เกาะตามซอกหิน
                dCtx.fillStyle = "#3f464e";
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#787878";
                bCtx.fillRect(0, 0, size, size);

                // ชั้นหินธรรมชาติ (Strata)
                for (let i = 0; i < 650; i++) {
                    const x = rand() * size;
                    const y = rand() * size;
                    const w = 18 + rand() * 68;
                    const h = 8 + rand() * 26;
                    const shade = Math.floor(42 + rand() * 56);
                    const warm = Math.floor((rand() - 0.5) * 14);
                    dCtx.fillStyle = `rgba(${shade + warm},${shade + 2},${shade - warm * 0.4 + 4},0.72)`;
                    dCtx.fillRect(x, y, w, h);
                    const bShade = Math.floor(30 + rand() * 200);
                    bCtx.fillStyle = `rgba(${bShade},${bShade},${bShade},0.7)`;
                    bCtx.fillRect(x, y, w, h);
                }
                // รอยร้าวและรอยแยกหินคมชัด
                for (let c = 0; c < 42; c++) {
                    let cx = rand() * size;
                    let cy = rand() * size;
                    dCtx.strokeStyle = "rgba(18, 22, 26, 0.72)";
                    dCtx.lineWidth = 1.5 + rand() * 2;
                    bCtx.strokeStyle = "#121212";
                    bCtx.lineWidth = 3;
                    dCtx.beginPath(); dCtx.moveTo(cx, cy);
                    bCtx.beginPath(); bCtx.moveTo(cx, cy);
                    for (let s = 0; s < 6; s++) {
                        cx += (rand() - 0.5) * 44;
                        cy += (rand() - 0.3) * 32;
                        dCtx.lineTo(cx, cy);
                        bCtx.lineTo(cx, cy);
                    }
                    dCtx.stroke();
                    bCtx.stroke();
                }
                // ตะไคร่เขียวธรรมชาติประปรายบนหิน
                for (let m = 0; m < 160; m++) {
                    const mx = rand() * size;
                    const my = rand() * size;
                    const mr = 6 + rand() * 18;
                    dCtx.fillStyle = `rgba(${42 + Math.floor(rand() * 24)},${68 + Math.floor(rand() * 32)},${36 + Math.floor(rand() * 18)},0.28)`;
                    dCtx.beginPath(); dCtx.arc(mx, my, mr, 0, Math.PI * 2); dCtx.fill();
                }
            } else if (type === "forest") {
                // พื้นป่าเขตร้อนธรรมชาติ: ดินร่วนปนหญ้า ใบไม้ร่วง และกรวดเล็ก (โทนสีธรรมชาติ ไม่สะท้อนนีออน)
                dCtx.fillStyle = "#2b4225";
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#7a7a7a";
                bCtx.fillRect(0, 0, size, size);

                // ปื้นดินและหย่อมหญ้าสีต่างกันแบบออร์แกนิก
                for (let p = 0; p < 140; p++) {
                    const px = rand() * size;
                    const py = rand() * size;
                    const pr = 14 + rand() * 44;
                    const isSoil = rand() < 0.34;
                    if (isSoil) {
                        dCtx.fillStyle = `rgba(${64 + Math.floor(rand() * 24)},${54 + Math.floor(rand() * 20)},${36 + Math.floor(rand() * 14)},0.34)`;
                    } else {
                        dCtx.fillStyle = `rgba(${34 + Math.floor(rand() * 28)},${66 + Math.floor(rand() * 38)},${28 + Math.floor(rand() * 20)},0.38)`;
                    }
                    dCtx.beginPath(); dCtx.arc(px, py, pr, 0, Math.PI * 2); dCtx.fill();
                }
                // ยอดหญ้าละเอียดและเศษใบไม้แห้ง
                for (let i = 0; i < 12000; i++) {
                    const x = rand() * size;
                    const y = rand() * size;
                    const len = 3 + rand() * 7;
                    const ang = rand() * Math.PI;
                    const g = Math.floor(54 + rand() * 58);
                    const r = Math.floor(g * (0.55 + rand() * 0.25));
                    const b = Math.floor(g * (0.35 + rand() * 0.18));
                    dCtx.strokeStyle = `rgba(${r},${g},${b},0.65)`;
                    dCtx.lineWidth = 1.2;
                    dCtx.beginPath();
                    dCtx.moveTo(x, y);
                    dCtx.lineTo(x + Math.cos(ang) * len, y + Math.sin(ang) * len);
                    dCtx.stroke();

                    const bv = Math.floor(75 + rand() * 125);
                    bCtx.fillStyle = `rgb(${bv},${bv},${bv})`;
                    bCtx.fillRect(x, y, 2, 2);
                }
                // กรวดเล็กและใบไม้ร่วงสีน้ำตาลทอง
                for (let i = 0; i < 420; i++) {
                    const x = rand() * size;
                    const y = rand() * size;
                    dCtx.fillStyle = rand() < 0.6 ? "rgba(118, 92, 54, 0.55)" : "rgba(130, 128, 118, 0.45)";
                    dCtx.beginPath();
                    dCtx.ellipse(x, y, 2 + rand() * 3, 1 + rand() * 2, rand() * Math.PI, 0, Math.PI * 2);
                    dCtx.fill();
                }
            } else if (type === "sand") {
                // ชายหาดทรายธรรมชาติละเอียด มีระลอกคลื่นลม เปลือกหอยและกรวดทราย
                dCtx.fillStyle = "#c9ab74";
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#808080";
                bCtx.fillRect(0, 0, size, size);

                for (let y = 0; y < size; y++) {
                    const wave = Math.sin((y / size) * Math.PI * 16) * 16 + Math.sin((y / size) * Math.PI * 6) * 8;
                    const bs = Math.max(0, Math.min(255, Math.floor(128 + wave)));
                    bCtx.fillStyle = `rgb(${bs},${bs},${bs})`;
                    bCtx.fillRect(0, y, size, 1);
                    const shade = Math.floor(wave * 0.42);
                    dCtx.fillStyle = `rgb(${201 + shade},${171 + shade},${116 + shade})`;
                    dCtx.fillRect(0, y, size, 1);
                }
                for (let i = 0; i < 14000; i++) {
                    const x = rand() * size;
                    const y = rand() * size;
                    const d = Math.floor((rand() - 0.5) * 38);
                    dCtx.fillStyle = `rgba(${198 + d},${168 + d},${114 + d},0.65)`;
                    dCtx.fillRect(x, y, 2, 2);
                }
                // เม็ดกรวดทรายสีเข้ม/สว่าง
                for (let i = 0; i < 320; i++) {
                    const x = rand() * size;
                    const y = rand() * size;
                    dCtx.fillStyle = rand() < 0.5 ? "rgba(245, 236, 215, 0.7)" : "rgba(112, 92, 62, 0.55)";
                    dCtx.fillRect(x, y, 2, 2);
                }
            } else if (type === "base_tile") {
                // พื้นลานคอนกรีตฐานทัพทหาร: ปูนขัดหยาบ รอยล้อรถ แนวเส้นรอยต่อ และคราบน้ำมันจางๆ
                dCtx.fillStyle = "#48515c";
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#7c7c7c";
                bCtx.fillRect(0, 0, size, size);

                for (let i = 0; i < 10000; i++) {
                    const x = rand() * size;
                    const y = rand() * size;
                    const v = Math.floor(58 + rand() * 44);
                    dCtx.fillStyle = `rgba(${v},${v + 4},${v + 8},0.55)`;
                    dCtx.fillRect(x, y, 2, 2);
                    const bv = Math.floor(95 + rand() * 75);
                    bCtx.fillStyle = `rgb(${bv},${bv},${bv})`;
                    bCtx.fillRect(x, y, 2, 2);
                }
                // รอยต่อแผ่นพื้นคอนกรีตขนาดใหญ่
                dCtx.strokeStyle = "rgba(20, 26, 34, 0.78)";
                dCtx.lineWidth = 4;
                dCtx.strokeRect(2, 2, size - 4, size - 4);
                dCtx.beginPath();
                dCtx.moveTo(size / 2, 0); dCtx.lineTo(size / 2, size);
                dCtx.moveTo(0, size / 2); dCtx.lineTo(size, size / 2);
                dCtx.stroke();

                bCtx.strokeStyle = "#1c1c1c";
                bCtx.lineWidth = 5;
                bCtx.strokeRect(2, 2, size - 4, size - 4);
                bCtx.beginPath();
                bCtx.moveTo(size / 2, 0); bCtx.lineTo(size / 2, size);
                bCtx.moveTo(0, size / 2); bCtx.lineTo(size, size / 2);
                bCtx.stroke();
            } else if (type === "bark") {
                // เปลือกไม้ลำต้นสมจริง มีร่องเปลือกแนวตั้ง
                dCtx.fillStyle = "#4a3525";
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#808080";
                bCtx.fillRect(0, 0, size, size);
                for (let x = 0; x < size; x += 3) {
                    const ridge = Math.sin(x * 0.16) * 24 + (rand() - 0.5) * 28;
                    const r = Math.max(25, Math.min(115, Math.floor(74 + ridge)));
                    const g = Math.max(18, Math.min(92, Math.floor(53 + ridge * 0.75)));
                    const b = Math.max(12, Math.min(72, Math.floor(37 + ridge * 0.55)));
                    dCtx.fillStyle = `rgb(${r},${g},${b})`;
                    dCtx.fillRect(x, 0, 3, size);
                    const bv = Math.max(20, Math.min(240, Math.floor(128 + ridge * 2.1)));
                    bCtx.fillStyle = `rgb(${bv},${bv},${bv})`;
                    bCtx.fillRect(x, 0, 3, size);
                }
            } else if (type === "foliage") {
                // พุ่มใบไม้ละเอียดหลายเฉดสีสำหรับเรือนยอดต้นไม้
                dCtx.fillStyle = "#264d21";
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#707070";
                bCtx.fillRect(0, 0, size, size);
                for (let i = 0; i < 4500; i++) {
                    const x = rand() * size;
                    const y = rand() * size;
                    const g = Math.floor(62 + rand() * 78);
                    const r = Math.floor(g * (0.42 + rand() * 0.22));
                    const b = Math.floor(g * (0.28 + rand() * 0.18));
                    dCtx.fillStyle = `rgba(${r},${g},${b},0.85)`;
                    dCtx.beginPath();
                    dCtx.ellipse(x, y, 4 + rand() * 8, 2 + rand() * 4, rand() * Math.PI, 0, Math.PI * 2);
                    dCtx.fill();
                    const bv = Math.floor(60 + rand() * 165);
                    bCtx.fillStyle = `rgb(${bv},${bv},${bv})`;
                    bCtx.fillRect(x, y, 4, 4);
                }
            } else if (type === "gunmetal") {
                // โลหะปืนรมดำขัดเสี้ยน (Brushed Anodized Gunmetal)
                dCtx.fillStyle = "#1e2631";
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#808080";
                bCtx.fillRect(0, 0, size, size);
                for (let y = 0; y < size; y++) {
                    const s = Math.floor(26 + rand() * 14);
                    dCtx.fillStyle = `rgb(${s},${s + 4},${s + 9})`;
                    dCtx.fillRect(0, y, size, 1);
                    const b = Math.floor(110 + rand() * 35);
                    bCtx.fillStyle = `rgb(${b},${b},${b})`;
                    bCtx.fillRect(0, y, size, 1);
                }
            } else if (type === "water") {
                // ผิวน้ำทะเลธรรมชาติ: ระลอกคลื่นละเอียดหลายความถี่ + สีน้ำทะเลลึก
                dCtx.fillStyle = "#0a4f6e";
                dCtx.fillRect(0, 0, size, size);
                bCtx.fillStyle = "#808080";
                bCtx.fillRect(0, 0, size, size);
                for (let y = 0; y < size; y += 2) {
                    for (let x = 0; x < size; x += 2) {
                        const v = Math.sin(x * 0.065) * Math.cos(y * 0.075) * 48
                            + Math.sin((x + y) * 0.042) * 32
                            + Math.cos((x - y * 1.3) * 0.11) * 18;
                        const c = Math.max(0, Math.min(255, Math.floor(128 + v)));
                        bCtx.fillStyle = `rgb(${c},${c},${c})`;
                        bCtx.fillRect(x, y, 2, 2);
                        const foam = v > 62 ? Math.min(45, (v - 62) * 1.4) : 0;
                        dCtx.fillStyle = `rgb(${Math.floor(10 + foam)},${Math.floor(76 + v * 0.25 + foam)},${Math.floor(108 + v * 0.3 + foam)})`;
                        dCtx.fillRect(x, y, 2, 2);
                    }
                }
            }

            const map = new THREE.CanvasTexture(diffCanvas);
            map.wrapS = THREE.RepeatWrapping;
            map.wrapT = THREE.RepeatWrapping;
            map.anisotropy = this.maxAnisotropy;
            if (THREE.sRGBEncoding !== undefined) {
                map.encoding = THREE.sRGBEncoding;
            }

            const bumpMap = new THREE.CanvasTexture(bumpCanvas);
            bumpMap.wrapS = THREE.RepeatWrapping;
            bumpMap.wrapT = THREE.RepeatWrapping;
            bumpMap.anisotropy = this.maxAnisotropy;

            this.cache[type] = { map, bumpMap };
            return this.cache[type];
        }
    };

    const Tactical3DRenderer = {
        initialized: false,
        cameraMode: "fps", // "fps" | "tps"
        container: null,
        scene: null,
        camera: null,
        renderer: null,
        clock: null,

        // World Groups
        worldGroup: null,
        lootGroup: null,
        soldiersGroup: null,
        fxGroup: null,
        waterMesh: null,
        waterBaseY: null,
        grassInst: null,
        grassTransforms: [],
        mapBuilt: false,

        // Optional External GLTF Cache
        gltfLoader: null,
        customModels: {},

        // Local Player Smooth State
        camPos: { x: 0, y: 2.3, z: 0 },
        camYaw: 0,
        camPitch: 0,
        walkBobPhase: 0,
        lastGridX: null,
        lastGridY: null,
        localMovingTimer: 0,

        // FPS Viewmodel (ปืนและมือสวมถุงมือยุทธวิธีในมุมมองบุคคลที่ 1)
        fpsRig: null,
        fpsGunMesh: null,
        fpsMuzzleFlash: null,
        fpsMuzzleLight: null,
        currentWeaponSignature: "",
        recoilOffset: 0,
        recoilPitch: 0,
        meleeSwingPhase: 0,

        // Soldiers Map (username -> Soldier3D Object)
        soldiers: new Map(),
        selfSoldier: null,

        // Ground Loot Map (uid -> Mesh)
        lootMeshes: new Map(),

        // Tactical Target Practice Dummies (id -> Dummy Object)
        dummyMeshes: new Map(),
        dummyGroup: null,

        // Tracking Beacon 3D
        trackerBeacon: null,

        // Active Transient VFX (Tracers, Sparks, Shell Casings, Muzzle Smoke)
        tracers: [],
        particles: [],
        shellCasings: [],
        smokePuffs: [],

        init: function () {
            if (this.initialized) return;
            if (typeof THREE === "undefined") {
                console.warn("Three.js not loaded yet.");
                return;
            }
            this.container = document.getElementById("viewport-3d");
            if (!this.container) return;

            this.initialized = true;
            this.clock = new THREE.Clock();

            // 1. Scene & Atmospheric Night Fog (ลดความหนาทึบจาก 0.0098 เหลือ 0.0032 ให้มองเห็นตัวละครฝ่ายตรงข้ามได้ชัดเจนในระยะไกล)
            this.scene = new THREE.Scene();
            this.scene.background = new THREE.Color(0x040812);
            this.scene.fog = new THREE.FogExp2(0x060c1a, 0.0032);

            // 2. Perspective Camera (มือถือใช้ระยะ Far 210 ม. เพื่อประหยัด GPU และคงความคมชัดทั้งแนวรบ; คอมพิวเตอร์ 480 ม.)
            this.isMobileDevice = /Android|iPhone|iPad|iPod|Mobile/i.test((navigator && navigator.userAgent) || "") || (window.innerWidth <= 920);
            this.isFastMobile = this.isMobileDevice || Boolean(document.body && document.body.classList.contains("mode-sighted-mobile"));
            this.lookDragYawOffset = 0;
            const w = this.container.clientWidth || 760;
            const h = this.container.clientHeight || 420;
            this.camera = new THREE.PerspectiveCamera(68, w / h, 0.12, this.isFastMobile ? 210 : 480);
            this.scene.add(this.camera);

            // 3. WebGL Renderer (คอมพิวเตอร์เต็มรูปแบบ PBR+Shadow; โหมดคนตาดีมือถือใช้ Fast 60 FPS Profile)
            this._frameCount = 0;
            this._lastLootSyncAt = -1;
            this.renderer = new THREE.WebGLRenderer({
                antialias: !this.isFastMobile,
                powerPreference: "high-performance"
            });
            this.renderer.setSize(w, h);
            this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, this.isFastMobile ? 1.0 : 2));
            this.renderer.shadowMap.enabled = !this.isFastMobile;
            if (!this.isFastMobile) {
                this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
            }
            if (THREE.ACESFilmicToneMapping !== undefined) {
                this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
                this.renderer.toneMappingExposure = this.isFastMobile ? 1.28 : 1.22;
            }
            if (THREE.sRGBEncoding !== undefined) {
                this.renderer.outputEncoding = THREE.sRGBEncoding;
            }
            PBRTextureFactory.setRenderer(this.renderer);
            this.container.appendChild(this.renderer.domElement);

            // 4. Cinematic Lighting (มือถือเพิ่มแสงหลักและตัด PointLight ยิบย่อยเพื่อเฟรมเรตลื่น 60 FPS คงที่)
            const hemiLight = new THREE.HemisphereLight(0x5274b8, 0x13261a, this.isFastMobile ? 1.18 : 0.72);
            hemiLight.position.set(0, 90, 0);
            this.scene.add(hemiLight);
            this.hemiLight = hemiLight;

            const moonLight = new THREE.DirectionalLight(0xc2dcff, this.isFastMobile ? 1.38 : 1.15);
            moonLight.position.set(75, 125, -80);
            moonLight.castShadow = !this.isFastMobile;
            if (!this.isFastMobile) {
                moonLight.shadow.mapSize.width = 2048;
                moonLight.shadow.mapSize.height = 2048;
                moonLight.shadow.camera.near = 10;
                moonLight.shadow.camera.far = 300;
                const d = 115;
                moonLight.shadow.camera.left = -d;
                moonLight.shadow.camera.right = d;
                moonLight.shadow.camera.top = d;
                moonLight.shadow.camera.bottom = -d;
                moonLight.shadow.bias = -0.0005;
            }
            this.scene.add(moonLight);
            this.mainDirLight = moonLight;

            // Subtle Player Fill Light attached to Camera (เฉพาะคอมพิวเตอร์ เพื่อไม่ให้มือถือคำนวณ PointLight ทุกพิกเซล)
            if (!this.isFastMobile) {
                const nvLight = new THREE.PointLight(0x38bdf8, 0.35, 16);
                this.camera.add(nvLight);
                this.nvLight = nvLight;
            }

            // Groups
            this.worldGroup = new THREE.Group();
            this.lootGroup = new THREE.Group();
            this.dummyGroup = new THREE.Group();
            this.soldiersGroup = new THREE.Group();
            this.fxGroup = new THREE.Group();
            this.scene.add(this.worldGroup);
            this.scene.add(this.lootGroup);
            this.scene.add(this.dummyGroup);
            this.scene.add(this.soldiersGroup);
            this.scene.add(this.fxGroup);

            // 5. Starfield & Glowing Full Moon
            this.createNightSky();

            // 6. FPS Weapon & Gloved Hands Rig
            this.initFPSViewmodel();

            // 7. 3D Tracking Beacon Pillar
            this.initTrackerBeacon();

            // 8. Initialize Optional GLTFLoader for Custom .glb Models
            if (typeof THREE.GLTFLoader === "function") {
                this.gltfLoader = new THREE.GLTFLoader();
            }

            // 9. Resize Listener
            window.addEventListener("resize", () => this.onResize());

            // 10. Start 60 FPS Render Loop
            this.animate();
        },

        onResize: function () {
            if (!this.container || !this.renderer || !this.camera) return;
            const w = this.container.clientWidth || 760;
            const h = this.container.clientHeight || 420;
            this.camera.aspect = w / h;
            this.camera.updateProjectionMatrix();
            this.renderer.setSize(w, h);
        },

        toggleCameraMode: function () {
            this.cameraMode = this.cameraMode === "fps" ? "tps" : "fps";
            const btn = document.getElementById("camera-mode-btn-text");
            if (btn) {
                btn.innerText = this.cameraMode === "fps" ? " มุมมอง: FPS (บุคคลที่ 1)" : " มุมมอง: TPS (บุคคลที่ 3)";
            }
            return this.cameraMode;
        },

        createNightSky: function () {
            // Multi-colored starfield
            const starGeo = new THREE.BufferGeometry();
            const count = 1300;
            const positions = new Float32Array(count * 3);
            const colors = new Float32Array(count * 3);
            for (let i = 0; i < count; i++) {
                const r = 200 + Math.random() * 60;
                const theta = Math.random() * Math.PI * 2;
                const phi = Math.random() * Math.PI * 0.47;
                positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
                positions[i * 3 + 1] = r * Math.cos(phi) + 12;
                positions[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);

                const tint = 0.8 + Math.random() * 0.2;
                colors[i * 3] = tint;
                colors[i * 3 + 1] = tint;
                colors[i * 3 + 2] = 0.95 + Math.random() * 0.05;
            }
            starGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
            starGeo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
            const starMat = new THREE.PointsMaterial({ size: 1.25, vertexColors: true, transparent: true, opacity: 0.9 });
            const stars = new THREE.Points(starGeo, starMat);
            this.scene.add(stars);
            this.starsMesh = stars;

            // Full Moon / Sun Sphere + Atmospheric Halo Sprite
            const moonGroup = new THREE.Group();
            moonGroup.position.set(85, 130, -95);
            const moonGeo = new THREE.SphereGeometry(8.5, 24, 24);
            const moonMat = new THREE.MeshBasicMaterial({ color: 0xf8fafc });
            const moon = new THREE.Mesh(moonGeo, moonMat);
            moonGroup.add(moon);
            this.moonMat = moonMat;

            const haloCanvas = document.createElement("canvas");
            haloCanvas.width = 128;
            haloCanvas.height = 128;
            const hCtx = haloCanvas.getContext("2d");
            const grad = hCtx.createRadialGradient(64, 64, 8, 64, 64, 64);
            grad.addColorStop(0, "rgba(186, 215, 255, 0.95)");
            grad.addColorStop(0.35, "rgba(96, 165, 250, 0.35)");
            grad.addColorStop(1, "rgba(15, 23, 42, 0.0)");
            hCtx.fillStyle = grad;
            hCtx.fillRect(0, 0, 128, 128);
            const haloTex = new THREE.CanvasTexture(haloCanvas);
            const haloSprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex, transparent: true, blending: THREE.AdditiveBlending }));
            haloSprite.scale.set(52, 52, 1);
            moonGroup.add(haloSprite);

            this.scene.add(moonGroup);
            this.moonGroup = moonGroup;

            // Gradient Atmospheric Sky Dome (ท้องฟ้าไล่เฉดสีธรรมชาติแทนพื้นหลังสีเดียว)
            const skyCanvas = document.createElement("canvas");
            skyCanvas.width = 64;
            skyCanvas.height = 256;
            this.skyCanvas = skyCanvas;
            this.skyTex = new THREE.CanvasTexture(skyCanvas);
            if (THREE.sRGBEncoding !== undefined) this.skyTex.encoding = THREE.sRGBEncoding;
            const skyDome = new THREE.Mesh(
                new THREE.SphereGeometry(360, 24, 16),
                new THREE.MeshBasicMaterial({ map: this.skyTex, side: THREE.BackSide, fog: false, depthWrite: false })
            );
            this.scene.add(skyDome);
            this.skyDome = skyDome;

            // Apply saved atmosphere theme if set
            let savedAtmos = "night";
            try { savedAtmos = localStorage.getItem("pk_3d_atmosphere") || "night"; } catch (e) {}
            this.setAtmosphere(savedAtmos, false);
        },

        updateSkyGradient: function (topHex, midHex, horizonHex) {
            if (!this.skyCanvas || !this.skyTex) return;
            const ctx = this.skyCanvas.getContext("2d");
            const g = ctx.createLinearGradient(0, 0, 0, 256);
            g.addColorStop(0.0, topHex);
            g.addColorStop(0.45, midHex);
            g.addColorStop(0.56, horizonHex);
            g.addColorStop(1.0, horizonHex);
            ctx.fillStyle = g;
            ctx.fillRect(0, 0, 64, 256);
            this.skyTex.needsUpdate = true;
        },

        atmosphereTheme: "night",

        setAtmosphere: function (theme, persist = true) {
            const valid = ["night", "sunset", "fog"];
            if (!valid.includes(theme)) theme = "night";
            this.atmosphereTheme = theme;
            if (persist) {
                try { localStorage.setItem("pk_3d_atmosphere", theme); } catch (e) {}
            }
            const configs = {
                night: {
                    bg: 0x060d1c, fogColor: 0x0b162a, fogDensity: 0.0026,
                    skyTop: "#030712", skyMid: "#0c1b36", skyHoriz: "#182c4d",
                    hemiSky: 0x6085c4, hemiGround: 0x162417, hemiInt: 0.85,
                    dirColor: 0xd0e4ff, dirInt: 1.28, dirPos: [75, 125, -80],
                    nvColor: 0x38bdf8, nvInt: 0.30,
                    starsVis: true, moonVis: true, moonColor: 0xf8fafc, moonPos: [85, 130, -95],
                    label: "🌙 กลางคืน"
                },
                sunset: {
                    bg: 0x261420, fogColor: 0x3f2228, fogDensity: 0.0032,
                    skyTop: "#1a102b", skyMid: "#5b2434", skyHoriz: "#e07a42",
                    hemiSky: 0xfba260, hemiGround: 0x241a18, hemiInt: 0.92,
                    dirColor: 0xffc785, dirInt: 1.48, dirPos: [120, 62, -90],
                    nvColor: 0xf59e0b, nvInt: 0.22,
                    starsVis: false, moonVis: true, moonColor: 0xfef08a, moonPos: [120, 58, -110],
                    label: "🌅 ยามเย็น"
                },
                fog: {
                    bg: 0x24313f, fogColor: 0x2c3c4c, fogDensity: 0.0036,
                    skyTop: "#243447", skyMid: "#475c70", skyHoriz: "#7c91a6",
                    hemiSky: 0xc2d4e6, hemiGround: 0x2b3d2f, hemiInt: 1.12,
                    dirColor: 0xf1f5f9, dirInt: 1.18, dirPos: [45, 110, -40],
                    nvColor: 0x7dd3fc, nvInt: 0.25,
                    starsVis: false, moonVis: false, moonColor: 0xe2e8f0, moonPos: [60, 120, -60],
                    label: "🌫️ หมอกรบ"
                }
            };
            const c = configs[theme] || configs.night;
            this.updateSkyGradient(c.skyTop, c.skyMid, c.skyHoriz);
            if (this.scene) {
                this.scene.background = new THREE.Color(c.bg);
                this.scene.fog = new THREE.FogExp2(c.fogColor, c.fogDensity);
            }
            if (this.hemiLight) {
                this.hemiLight.color.setHex(c.hemiSky);
                this.hemiLight.groundColor.setHex(c.hemiGround);
                this.hemiLight.intensity = c.hemiInt;
            }
            if (this.mainDirLight) {
                this.mainDirLight.color.setHex(c.dirColor);
                this.mainDirLight.intensity = c.dirInt;
                this.mainDirLight.position.set(c.dirPos[0], c.dirPos[1], c.dirPos[2]);
            }
            if (this.nvLight) {
                this.nvLight.color.setHex(c.nvColor);
                this.nvLight.intensity = c.nvInt;
            }
            if (this.starsMesh) this.starsMesh.visible = c.starsVis;
            if (this.moonGroup) {
                this.moonGroup.visible = c.moonVis;
                this.moonGroup.position.set(c.moonPos[0], c.moonPos[1], c.moonPos[2]);
            }
            if (this.moonMat) this.moonMat.color.setHex(c.moonColor);
            const btn = document.getElementById("sighted-theme-btn");
            if (btn) btn.textContent = c.label;
            return theme;
        },

        cycleAtmosphere: function () {
            const order = ["night", "sunset", "fog"];
            const idx = order.indexOf(this.atmosphereTheme);
            const next = order[(idx + 1) % order.length];
            this.setAtmosphere(next, true);
            return next;
        },

        resetMapState: function (newX, newY, newAngle) {
            this.mapBuilt = false;
            if (this.soldiersGroup) {
                while (this.soldiersGroup.children.length > 0) {
                    this.soldiersGroup.remove(this.soldiersGroup.children[0]);
                }
            }
            if (this.soldiers) this.soldiers.clear();

            if (this.dummyGroup) {
                while (this.dummyGroup.children.length > 0) {
                    this.dummyGroup.remove(this.dummyGroup.children[0]);
                }
            }
            if (this.dummyMeshes) this.dummyMeshes.clear();

            if (this.lootGroup) {
                while (this.lootGroup.children.length > 0) {
                    this.lootGroup.remove(this.lootGroup.children[0]);
                }
            }
            if (this.lootMeshes) this.lootMeshes.clear();

            if (newX !== undefined && newY !== undefined) {
                const targetW = gridToWorld(newX, newY);
                const targetYaw = gameAngleToRad(newAngle || 0);
                this.camPos.x = targetW.x;
                this.camPos.y = 1.65;
                this.camPos.z = targetW.z;
                this.camYaw = targetYaw;
                this.lastGridX = newX;
                this.lastGridY = newY;
                if (this.camera) {
                    this.camera.position.set(targetW.x, 1.65, targetW.z);
                    this.camera.rotation.set(0, targetYaw, 0);
                }
            } else {
                this.lastGridX = null;
                this.lastGridY = null;
            }
        },

        updatePlayerCoords: function (newX, newY) {
            if (newX === undefined || newY === undefined) return;
            const nx = Number(newX);
            const ny = Number(newY);
            if (!Number.isFinite(nx) || !Number.isFinite(ny)) return;
            if (this.lastGridX !== null && this.lastGridY !== null) {
                const dist = Math.hypot(nx - this.lastGridX, ny - this.lastGridY);
                if (dist > 5) {
                    const targetW = gridToWorld(nx, ny);
                    this.camPos.x = targetW.x;
                    this.camPos.z = targetW.z;
                    if (this.camera) {
                        this.camera.position.x = targetW.x;
                        this.camera.position.z = targetW.z;
                    }
                } else if (dist > 0.01) {
                    this.localMovingTimer = 0.28;
                }
            } else {
                const targetW = gridToWorld(nx, ny);
                this.camPos.x = targetW.x;
                this.camPos.z = targetW.z;
            }
            this.lastGridX = nx;
            this.lastGridY = ny;
        },

        updatePlayerAngle: function (newAngle) {
            const ang = Number(newAngle);
            if (!Number.isFinite(ang)) return;
            if (!this.initialized) {
                this.camYaw = gameAngleToRad(ang);
            }
        },

        setLookDragYawOffset: function (offsetRad) {
            const val = Number(offsetRad);
            this.lookDragYawOffset = Number.isFinite(val) ? Math.max(-0.75, Math.min(0.75, val)) : 0;
        },

        makeWorldMaterial: function (stdOpts) {
            if (this.isFastMobile) {
                const lambertOpts = {};
                if (stdOpts.map) lambertOpts.map = stdOpts.map;
                if (stdOpts.color !== undefined) lambertOpts.color = stdOpts.color;
                if (stdOpts.transparent) lambertOpts.transparent = true;
                if (stdOpts.opacity !== undefined) lambertOpts.opacity = stdOpts.opacity;
                if (stdOpts.side !== undefined) lambertOpts.side = stdOpts.side;
                return new THREE.MeshLambertMaterial(lambertOpts);
            }
            return new THREE.MeshStandardMaterial(stdOpts);
        },

        buildMapFromGrid: function (mapGrid, forceRebuild = false) {
            if (!this.initialized) this.init();
            if (!this.scene || !Array.isArray(mapGrid) || mapGrid.length === 0) return;
            if (this.mapBuilt && !forceRebuild) return;
            this.mapBuilt = true;

            while (this.worldGroup.children.length > 0) {
                this.worldGroup.remove(this.worldGroup.children[0]);
            }

            // 1. Realistic Animated Ocean Plane with Diffuse + Wave Bump Map & Specular Reflections
            const waterTex = PBRTextureFactory.get("water");
            waterTex.map.repeat.set(32, 32);
            waterTex.bumpMap.repeat.set(32, 32);
            const waterSegs = this.isFastMobile ? 8 : 48;
            const waterGeo = new THREE.PlaneGeometry(560, 560, waterSegs, waterSegs);
            waterGeo.rotateX(-Math.PI / 2);
            const posAttr = waterGeo.attributes.position;
            this.waterBaseY = new Float32Array(posAttr.count);
            for (let i = 0; i < posAttr.count; i++) {
                this.waterBaseY[i] = posAttr.getY(i);
            }
            const waterMat = this.makeWorldMaterial({
                map: waterTex.map,
                color: 0x1e6b8a,
                roughness: 0.14,
                metalness: 0.62,
                bumpMap: waterTex.bumpMap,
                bumpScale: 0.22
            });
            this.waterMesh = new THREE.Mesh(waterGeo, waterMat);
            this.waterMesh.position.y = -0.35;
            this.waterMesh.receiveShadow = !this.isFastMobile;
            this.worldGroup.add(this.waterMesh);

            // Categorize tiles for InstancedMesh rendering
            const floorBuckets = {
                gold: [],
                cream: [],
                crimson: [],
                green: [],
                darkgreen: []
            };
            const bunkerWalls = [];
            const cliffWalls = [];
            const trees = [];
            const grassClumps = [];
            const groundRocks = [];
            const specialStructures = [];

            mapGrid.forEach((t) => {
                const pos = gridToWorld(t.x, t.y);
                const tileEntry = { x: pos.x, z: pos.z, gx: t.x, gy: t.y };
                if (t.where === "wall") {
                    if (t.color === "darkgray") {
                        cliffWalls.push(tileEntry);
                    } else {
                        bunkerWalls.push(tileEntry);
                    }
                    floorBuckets.darkgreen.push(tileEntry);
                    return;
                }
                if (t.color === "blue") {
                    return;
                }
                if (floorBuckets[t.color]) {
                    floorBuckets[t.color].push(tileEntry);
                } else {
                    floorBuckets.green.push(tileEntry);
                }

                // Scatter 3D Multi-Tier Natural Trees, Crossed Grass Tufts & Small Ground Boulders
                if ((t.color === "green" || t.color === "darkgreen") && t.where === "where") {
                    const hash = ((t.x * 73856093) ^ (t.y * 19349663)) >>> 0;
                    if (hash % 100 < (t.color === "darkgreen" ? 36 : 22)) {
                        const ox = ((hash % 17) / 17.0 - 0.5) * 1.75;
                        const oz = (((hash >> 4) % 17) / 17.0 - 0.5) * 1.75;
                        const scale = 0.82 + ((hash % 13) / 13.0) * 0.78;
                        const leanX = (((hash >> 8) % 9) / 9.0 - 0.5) * 0.08;
                        const leanZ = (((hash >> 11) % 9) / 9.0 - 0.5) * 0.08;
                        trees.push({ x: pos.x + ox, z: pos.z + oz, scale, leanX, leanZ, hash });
                    }
                    if (hash % 100 < 58 && grassClumps.length < 2600) {
                        const gx = pos.x + (((hash >> 2) % 23) / 23.0 - 0.5) * 3.0;
                        const gz = pos.z + (((hash >> 5) % 23) / 23.0 - 0.5) * 3.0;
                        grassClumps.push({ x: gx, z: gz, phase: (hash % 31) * 0.2, scale: 0.72 + (hash % 8) * 0.09, hash });
                    }
                    if (hash % 100 >= 91 && groundRocks.length < 280) {
                        const rx = pos.x + (((hash >> 3) % 19) / 19.0 - 0.5) * 2.4;
                        const rz = pos.z + (((hash >> 7) % 19) / 19.0 - 0.5) * 2.4;
                        groundRocks.push({ x: rx, z: rz, scale: 0.35 + (hash % 7) * 0.08, rot: (hash % 12) * 0.5 });
                    }
                }

                if (t.where === "commander" || t.where === "armory" || t.where === "objective") {
                    specialStructures.push({ x: pos.x, z: pos.z, type: t.where });
                }
            });

            // Continuous Seamless Island Bedrock Underlay (ดินธรรมชาติรองพื้นไร้รอยต่อ)
            const islandBaseGeo = new THREE.PlaneGeometry(440, 440, 1, 1);
            islandBaseGeo.rotateX(-Math.PI / 2);
            const islandBaseMat = this.makeWorldMaterial({
                color: 0x1d2b1a,
                roughness: 0.96,
                metalness: 0.02
            });
            const islandBaseMesh = new THREE.Mesh(islandBaseGeo, islandBaseMat);
            islandBaseMesh.position.set(0, 0.0, 0);
            islandBaseMesh.receiveShadow = !this.isFastMobile;
            this.worldGroup.add(islandBaseMesh);

            // High-Def 512px PBR Floor Tiles + Organic Rotation & Subtle Color Variation (ลดลายตารางซ้ำแบบสมจริง)
            const tileGeo = new THREE.PlaneGeometry(TILE_SIZE * 1.012, TILE_SIZE * 1.012);
            tileGeo.rotateX(-Math.PI / 2);
            const sandTex = PBRTextureFactory.get("sand");
            const baseTex = PBRTextureFactory.get("base_tile");
            const forestTex = PBRTextureFactory.get("forest");

            const floorMats = {
                gold: this.makeWorldMaterial({ map: sandTex.map, bumpMap: sandTex.bumpMap, bumpScale: 0.11, color: 0xf4ead2, roughness: 0.90, metalness: 0.03 }),
                cream: this.makeWorldMaterial({ map: baseTex.map, bumpMap: baseTex.bumpMap, bumpScale: 0.11, color: 0xdbe3ec, roughness: 0.68, metalness: 0.18 }),
                crimson: this.makeWorldMaterial({ map: baseTex.map, bumpMap: baseTex.bumpMap, bumpScale: 0.11, color: 0xa64444, roughness: 0.66, metalness: 0.18 }),
                green: this.makeWorldMaterial({ map: forestTex.map, bumpMap: forestTex.bumpMap, bumpScale: 0.16, color: 0xc2d8a8, roughness: 0.93, metalness: 0.02 }),
                darkgreen: this.makeWorldMaterial({ map: forestTex.map, bumpMap: forestTex.bumpMap, bumpScale: 0.18, color: 0x8ea87c, roughness: 0.96, metalness: 0.02 })
            };

            const dummy = new THREE.Object3D();
            const tmpColor = new THREE.Color();
            Object.keys(floorBuckets).forEach((k) => {
                const list = floorBuckets[k];
                if (!list.length) return;
                const iMesh = new THREE.InstancedMesh(tileGeo, floorMats[k], list.length);
                iMesh.receiveShadow = !this.isFastMobile;
                const isOrganic = (k === "green" || k === "darkgreen" || k === "gold");
                list.forEach((p, idx) => {
                    const h = (((p.gx || 0) * 374761393) ^ ((p.gy || 0) * 668265263)) >>> 0;
                    dummy.position.set(p.x, 0.02, p.z);
                    dummy.scale.set(1, 1, 1);
                    dummy.rotation.set(0, isOrganic ? (h % 4) * (Math.PI / 2) : 0, 0);
                    dummy.updateMatrix();
                    iMesh.setMatrixAt(idx, dummy.matrix);
                    if (isOrganic && typeof iMesh.setColorAt === "function") {
                        const shade = 0.88 + ((h % 25) / 25.0) * 0.22;
                        tmpColor.setRGB(shade, shade * (0.98 + ((h >> 5) % 5) * 0.01), shade * 0.95);
                        iMesh.setColorAt(idx, tmpColor);
                    }
                });
                iMesh.instanceMatrix.needsUpdate = true;
                if (iMesh.instanceColor) iMesh.instanceColor.needsUpdate = true;
                this.worldGroup.add(iMesh);
            });

            // 2. Bunker Concrete Walls with 512px Weathered PBR Bump Texture & Architectural Parapet Cap
            if (bunkerWalls.length > 0) {
                const concTex = PBRTextureFactory.get("concrete");
                const wallGeo = new THREE.BoxGeometry(TILE_SIZE, 4.4, TILE_SIZE);
                const wallMat = this.makeWorldMaterial({
                    map: concTex.map,
                    bumpMap: concTex.bumpMap,
                    bumpScale: 0.18,
                    roughness: 0.78,
                    metalness: 0.14
                });
                const capGeo = new THREE.BoxGeometry(TILE_SIZE * 1.04, 0.24, TILE_SIZE * 1.04);
                const capMat = this.makeWorldMaterial({
                    color: 0x3b4450,
                    roughness: 0.65,
                    metalness: 0.25
                });
                const wallInst = new THREE.InstancedMesh(wallGeo, wallMat, bunkerWalls.length);
                const capInst = new THREE.InstancedMesh(capGeo, capMat, bunkerWalls.length);
                wallInst.castShadow = !this.isFastMobile;
                wallInst.receiveShadow = !this.isFastMobile;
                capInst.castShadow = !this.isFastMobile;
                capInst.receiveShadow = !this.isFastMobile;
                bunkerWalls.forEach((w, idx) => {
                    dummy.position.set(w.x, 2.2, w.z);
                    dummy.scale.set(1, 1, 1);
                    dummy.rotation.set(0, 0, 0);
                    dummy.updateMatrix();
                    wallInst.setMatrixAt(idx, dummy.matrix);

                    dummy.position.set(w.x, 4.46, w.z);
                    dummy.updateMatrix();
                    capInst.setMatrixAt(idx, dummy.matrix);
                });
                wallInst.instanceMatrix.needsUpdate = true;
                capInst.instanceMatrix.needsUpdate = true;
                this.worldGroup.add(wallInst, capInst);
            }

            // 3. Natural Sculpted Mountain Cliffs (โขดหินผาบิดรูปออร์แกนิก + ลายหินแกรนิตตะไคร่ 512px)
            if (cliffWalls.length > 0) {
                const rockTex = PBRTextureFactory.get("rock");
                const cliffGeo = new THREE.IcosahedronGeometry(TILE_SIZE * 0.86, this.isFastMobile ? 1 : 2);
                const cPos = cliffGeo.attributes.position;
                for (let i = 0; i < cPos.count; i++) {
                    const vx = cPos.getX(i), vy = cPos.getY(i), vz = cPos.getZ(i);
                    const n = 1.0 + Math.sin(vx * 1.7 + vy * 2.1) * 0.11 + Math.cos(vz * 1.9 - vx * 1.3) * 0.09;
                    cPos.setXYZ(i, vx * n, vy * n, vz * n);
                }
                cliffGeo.computeVertexNormals();
                const cliffMat = this.makeWorldMaterial({
                    map: rockTex.map,
                    bumpMap: rockTex.bumpMap,
                    bumpScale: 0.32,
                    roughness: 0.88,
                    metalness: 0.08,
                    flatShading: false
                });
                const cliffInst = new THREE.InstancedMesh(cliffGeo, cliffMat, cliffWalls.length);
                cliffInst.castShadow = !this.isFastMobile;
                cliffInst.receiveShadow = !this.isFastMobile;
                cliffWalls.forEach((c, idx) => {
                    const hScale = 1.60 + ((c.gx * 19 + c.gy * 31) % 10) * 0.21;
                    dummy.position.set(c.x, 1.85 * hScale, c.z);
                    dummy.scale.set(1.24, hScale * 1.32, 1.24);
                    dummy.rotation.set(
                        ((c.gx * 7) % 5) * 0.12,
                        ((c.gx + c.gy) % 6) * 0.55,
                        ((c.gy * 11) % 5) * 0.12
                    );
                    dummy.updateMatrix();
                    cliffInst.setMatrixAt(idx, dummy.matrix);
                    if (typeof cliffInst.setColorAt === "function") {
                        const rs = 0.82 + ((c.gx * 13 + c.gy * 7) % 10) * 0.032;
                        tmpColor.setRGB(rs, rs * 0.99, rs * 0.96);
                        cliffInst.setColorAt(idx, tmpColor);
                    }
                });
                cliffInst.instanceMatrix.needsUpdate = true;
                if (cliffInst.instanceColor) cliffInst.instanceColor.needsUpdate = true;
                this.worldGroup.add(cliffInst);
            }

            // 3.5 Scattered Natural Ground Boulders (ก้อนหินธรรมชาติประปรายตามป่า)
            if (groundRocks.length > 0) {
                const rockTex = PBRTextureFactory.get("rock");
                const boulderGeo = new THREE.DodecahedronGeometry(0.85, this.isFastMobile ? 0 : 1);
                const boulderMat = this.makeWorldMaterial({
                    map: rockTex.map,
                    bumpMap: rockTex.bumpMap,
                    bumpScale: 0.22,
                    roughness: 0.90,
                    metalness: 0.05
                });
                const boulderInst = new THREE.InstancedMesh(boulderGeo, boulderMat, groundRocks.length);
                boulderInst.castShadow = !this.isFastMobile;
                boulderInst.receiveShadow = !this.isFastMobile;
                groundRocks.forEach((rk, idx) => {
                    dummy.position.set(rk.x, 0.22 * rk.scale, rk.z);
                    dummy.scale.set(rk.scale * 1.3, rk.scale * 0.72, rk.scale * 1.1);
                    dummy.rotation.set(0.15, rk.rot, 0.1);
                    dummy.updateMatrix();
                    boulderInst.setMatrixAt(idx, dummy.matrix);
                });
                boulderInst.instanceMatrix.needsUpdate = true;
                this.worldGroup.add(boulderInst);
            }

            // 4. Multi-Tiered Natural Jungle Trees (ลำต้นเปลือกไม้ 512px + เรือนยอดพุ่มใบ 3 ชั้นสีธรรมชาติ)
            if (trees.length > 0) {
                const barkTex = PBRTextureFactory.get("bark");
                const foliageTex = PBRTextureFactory.get("foliage");
                const trunkGeo = new THREE.CylinderGeometry(0.16, 0.34, 2.8, this.isFastMobile ? 6 : 10);
                const trunkMat = this.makeWorldMaterial({
                    map: barkTex.map,
                    bumpMap: barkTex.bumpMap,
                    bumpScale: 0.22,
                    roughness: 0.94
                });
                const leavesLowGeo = new THREE.IcosahedronGeometry(1.90, 1);
                const leavesMidGeo = new THREE.IcosahedronGeometry(1.52, 1);
                const leavesTopGeo = new THREE.IcosahedronGeometry(1.08, 1);
                const leavesMat = this.makeWorldMaterial({
                    map: foliageTex.map,
                    bumpMap: foliageTex.bumpMap,
                    bumpScale: 0.18,
                    color: 0xd9ecd0,
                    roughness: 0.84,
                    flatShading: false
                });

                const trunkInst = new THREE.InstancedMesh(trunkGeo, trunkMat, trees.length);
                const leavesLowInst = new THREE.InstancedMesh(leavesLowGeo, leavesMat, trees.length);
                const leavesMidInst = new THREE.InstancedMesh(leavesMidGeo, leavesMat, trees.length);
                const leavesTopInst = new THREE.InstancedMesh(leavesTopGeo, leavesMat, trees.length);
                trunkInst.castShadow = !this.isFastMobile;
                leavesLowInst.castShadow = !this.isFastMobile;
                leavesMidInst.castShadow = !this.isFastMobile;
                leavesTopInst.castShadow = !this.isFastMobile;
                leavesLowInst.receiveShadow = !this.isFastMobile;

                trees.forEach((tr, idx) => {
                    const yaw = (tr.hash % 62) * 0.1;
                    dummy.position.set(tr.x, 1.38 * tr.scale, tr.z);
                    dummy.scale.set(tr.scale, tr.scale, tr.scale);
                    dummy.rotation.set(tr.leanX, yaw, tr.leanZ);
                    dummy.updateMatrix();
                    trunkInst.setMatrixAt(idx, dummy.matrix);

                    dummy.position.set(tr.x + tr.leanZ * 1.4, 2.85 * tr.scale, tr.z - tr.leanX * 1.4);
                    dummy.scale.set(tr.scale * 1.08, tr.scale * 0.86, tr.scale * 1.05);
                    dummy.rotation.set(0, yaw, 0);
                    dummy.updateMatrix();
                    leavesLowInst.setMatrixAt(idx, dummy.matrix);

                    dummy.position.set(tr.x + tr.leanZ * 1.8, 3.85 * tr.scale, tr.z - tr.leanX * 1.8);
                    dummy.scale.set(tr.scale * 1.0, tr.scale * 0.88, tr.scale * 1.0);
                    dummy.rotation.set(0, yaw + 0.6, 0);
                    dummy.updateMatrix();
                    leavesMidInst.setMatrixAt(idx, dummy.matrix);

                    dummy.position.set(tr.x + tr.leanZ * 2.1, 4.70 * tr.scale, tr.z - tr.leanX * 2.1);
                    dummy.scale.set(tr.scale * 0.95, tr.scale * 0.90, tr.scale * 0.95);
                    dummy.rotation.set(0, yaw + 1.2, 0);
                    dummy.updateMatrix();
                    leavesTopInst.setMatrixAt(idx, dummy.matrix);

                    if (typeof leavesLowInst.setColorAt === "function") {
                        const gVar = 0.78 + ((tr.hash % 19) / 19.0) * 0.32;
                        tmpColor.setRGB(gVar * 0.86, gVar, gVar * 0.78);
                        leavesLowInst.setColorAt(idx, tmpColor);
                        tmpColor.setRGB(gVar * 0.92, Math.min(1.15, gVar * 1.06), gVar * 0.82);
                        leavesMidInst.setColorAt(idx, tmpColor);
                        tmpColor.setRGB(gVar * 0.98, Math.min(1.22, gVar * 1.14), gVar * 0.84);
                        leavesTopInst.setColorAt(idx, tmpColor);
                    }
                });
                trunkInst.instanceMatrix.needsUpdate = true;
                leavesLowInst.instanceMatrix.needsUpdate = true;
                leavesMidInst.instanceMatrix.needsUpdate = true;
                leavesTopInst.instanceMatrix.needsUpdate = true;
                if (leavesLowInst.instanceColor) leavesLowInst.instanceColor.needsUpdate = true;
                if (leavesMidInst.instanceColor) leavesMidInst.instanceColor.needsUpdate = true;
                if (leavesTopInst.instanceColor) leavesTopInst.instanceColor.needsUpdate = true;
                this.worldGroup.add(trunkInst, leavesLowInst, leavesMidInst, leavesTopInst);
            }

            // 5. 3D Wind-Swaying Crossed Natural Grass Tufts (กอหญ้าธรรมชาติหลายใบพริ้วไหว)
            const effectiveGrass = this.isFastMobile ? grassClumps.filter((_, idx) => idx % 2 === 0) : grassClumps;
            if (effectiveGrass.length > 0) {
                const grassGeo = new THREE.ConeGeometry(0.28, 0.72, this.isFastMobile ? 3 : 5);
                const grassMat = this.makeWorldMaterial({
                    color: 0x4b7a38,
                    roughness: 0.88,
                    flatShading: false
                });
                this.grassInst = new THREE.InstancedMesh(grassGeo, grassMat, effectiveGrass.length);
                this.grassTransforms = effectiveGrass;
                effectiveGrass.forEach((g, idx) => {
                    dummy.position.set(g.x, 0.30 * g.scale, g.z);
                    dummy.scale.set(g.scale * 1.15, g.scale, g.scale * 1.15);
                    dummy.rotation.set(0, g.phase, 0);
                    dummy.updateMatrix();
                    this.grassInst.setMatrixAt(idx, dummy.matrix);
                    if (typeof this.grassInst.setColorAt === "function") {
                        const gs = 0.78 + (((g.hash || idx) % 15) / 15.0) * 0.38;
                        tmpColor.setRGB(gs * 0.92, gs, gs * 0.76);
                        this.grassInst.setColorAt(idx, tmpColor);
                    }
                });
                this.grassInst.instanceMatrix.needsUpdate = true;
                if (this.grassInst.instanceColor) this.grassInst.instanceColor.needsUpdate = true;
                this.worldGroup.add(this.grassInst);
            }

            // 6. Base Floodlights, Tactical Sandbags & Glowing Interactive Structures
            const buildBaseFloodlight = (gx, gy, colorHex) => {
                const p = gridToWorld(gx, gy);
                if (!this.isFastMobile) {
                    const light = new THREE.PointLight(colorHex, 2.2, 48);
                    light.position.set(p.x, 8.5, p.z);
                    this.worldGroup.add(light);
                }

                const pole = new THREE.Mesh(
                    new THREE.CylinderGeometry(0.12, 0.16, 8.2, 8),
                    this.makeWorldMaterial({ color: 0x334155, metalness: 0.7, roughness: 0.3 })
                );
                pole.position.set(p.x + 1.8, 4.1, p.z + 1.8);
                const lamp = new THREE.Mesh(
                    new THREE.BoxGeometry(0.65, 0.3, 0.45),
                    new THREE.MeshBasicMaterial({ color: colorHex })
                );
                lamp.position.set(p.x + 1.8, 8.2, p.z + 1.8);
                this.worldGroup.add(pole, lamp);
            };

            buildBaseFloodlight(50, 16, 0x38bdf8); // Alpha Base
            buildBaseFloodlight(50, 84, 0xf87171); // Bravo Base

            specialStructures.forEach((st) => {
                const col = st.type === "commander" ? 0x38bdf8 : (st.type === "armory" ? 0xf59e0b : 0xef4444);
                const group = new THREE.Group();
                group.position.set(st.x, 0, st.z);

                const pedestal = new THREE.Mesh(
                    new THREE.CylinderGeometry(1.25, 1.45, 0.95, 12),
                    this.makeWorldMaterial({ color: 0x1e293b, metalness: 0.65, roughness: 0.32 })
                );
                pedestal.position.y = 0.48;

                const holoRing = new THREE.Mesh(
                    new THREE.TorusGeometry(1.05, 0.06, 8, 20),
                    new THREE.MeshBasicMaterial({ color: col })
                );
                holoRing.rotation.x = Math.PI / 2;
                holoRing.position.y = 1.05;

                const core = new THREE.Mesh(
                    new THREE.OctahedronGeometry(0.45, 0),
                    new THREE.MeshBasicMaterial({ color: col, wireframe: true })
                );
                core.position.y = 1.65;

                group.add(pedestal, holoRing, core);
                if (!this.isFastMobile) {
                    const ptLight = new THREE.PointLight(col, 1.4, 14);
                    ptLight.position.y = 1.8;
                    group.add(ptLight);
                }
                this.worldGroup.add(group);
            });

            // ฐานทัพเรืองแสงแยกฝ่าย Alpha (สีเขียว) vs Bravo (สีส้มแดง) บนแผนที่สมรภูมิ 100x100
            if (Array.isArray(mapGrid) && mapGrid.length > 1000) {
                const baseMarkers = [
                    { gx: 50, gy: 16, col: 0x22c55e },
                    { gx: 50, gy: 84, col: 0xf97316 }
                ];
                baseMarkers.forEach((bm) => {
                    const wp = gridToWorld(bm.gx, bm.gy);
                    const bGroup = new THREE.Group();
                    bGroup.position.set(wp.x, 0, wp.z);

                    const baseRing = new THREE.Mesh(
                        new THREE.RingGeometry(2.8, 3.25, 24),
                        new THREE.MeshBasicMaterial({ color: bm.col, side: THREE.DoubleSide, transparent: true, opacity: 0.42 })
                    );
                    baseRing.rotation.x = -Math.PI / 2;
                    baseRing.position.y = 0.08;

                    const baseBeam = new THREE.Mesh(
                        new THREE.CylinderGeometry(0.18, 0.65, 14, 12, 1, true),
                        new THREE.MeshBasicMaterial({ color: bm.col, transparent: true, opacity: 0.14, side: THREE.DoubleSide })
                    );
                    baseBeam.position.y = 7.0;

                    bGroup.add(baseRing, baseBeam);
                    if (!this.isFastMobile) {
                        const baseLight = new THREE.PointLight(bm.col, 1.3, 20);
                        baseLight.position.y = 3.2;
                        bGroup.add(baseLight);
                    }
                    this.worldGroup.add(bGroup);
                });
            }
        },

        // =========================================================================
        //  FPS 3D WEAPON VIEWMODEL (ปืนละเอียดสูง + มือสวมถุงมือยุทธวิธี + เลเซอร์ + ปลอกกระสุน)
        // =========================================================================
        initFPSViewmodel: function () {
            this.fpsRig = new THREE.Group();
            this.fpsRig.position.set(0.30, -0.27, -0.56);
            this.camera.add(this.fpsRig);

            // Muzzle Flash Light & Starburst Mesh
            this.fpsMuzzleLight = new THREE.PointLight(0xffb703, 0, 18);
            this.fpsMuzzleLight.position.set(0, 0.08, -0.92);
            this.fpsRig.add(this.fpsMuzzleLight);

            const flashGroup = new THREE.Group();
            const fMat = new THREE.MeshBasicMaterial({ color: 0xfff3b0, transparent: true, opacity: 0, blending: THREE.AdditiveBlending });
            const coreSpike = new THREE.Mesh(new THREE.ConeGeometry(0.09, 0.34, 6), fMat);
            coreSpike.rotation.x = -Math.PI / 2;
            const crossSpike = new THREE.Mesh(new THREE.OctahedronGeometry(0.13, 0), fMat);
            flashGroup.add(coreSpike, crossSpike);
            flashGroup.position.set(0, 0.05, -0.82);
            this.fpsMuzzleFlash = flashGroup;
            this.fpsMuzzleFlashMat = fMat;
            this.fpsRig.add(this.fpsMuzzleFlash);

            this.rebuildFPSWeaponModel({ category: "melee", id: "knife" });
        },

        rebuildFPSWeaponModel: function (weaponObj) {
            if (!this.fpsRig) return;
            const sig = weaponObj ? (weaponObj.empty ? "empty" : `${weaponObj.category}_${weaponObj.id}`) : "knife";
            if (sig === this.currentWeaponSignature) return;
            this.currentWeaponSignature = sig;

            if (this.fpsGunMesh) {
                this.fpsRig.remove(this.fpsGunMesh);
                this.fpsGunMesh = null;
            }
            if (weaponObj && weaponObj.empty) return;

            const group = new THREE.Group();
            const gunTex = PBRTextureFactory.get("gunmetal");
            // หมายเหตุ: ไม่ใช้ metalness สูงเกินไปเมื่อไม่มี scene.environment (มิฉะนั้นบนมือถือ/WebView อาวุธจะดำสนิท!)
            const darkMetal = this.isFastMobile
                ? new THREE.MeshPhongMaterial({
                    map: gunTex.map,
                    color: 0x4b5c6e,
                    specular: 0x94a3b8,
                    shininess: 55
                })
                : new THREE.MeshStandardMaterial({
                    map: gunTex.map,
                    bumpMap: gunTex.bumpMap,
                    bumpScale: 0.025,
                    color: 0x3b4a5c,
                    roughness: 0.36,
                    metalness: 0.45
                });
            const steelMat = this.isFastMobile
                ? new THREE.MeshPhongMaterial({
                    map: gunTex.map,
                    color: 0xdbeafe,
                    specular: 0xffffff,
                    shininess: 90
                })
                : new THREE.MeshStandardMaterial({
                    map: gunTex.map,
                    color: 0xdce6f2,
                    roughness: 0.24,
                    metalness: 0.52
                });
            const polymerMat = this.isFastMobile
                ? new THREE.MeshLambertMaterial({ color: 0x263242 })
                : new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.72, metalness: 0.15 });
            const gloveMat = this.isFastMobile
                ? new THREE.MeshLambertMaterial({ color: 0x334155 })
                : new THREE.MeshStandardMaterial({ color: 0x283548, roughness: 0.72 });
            const sleeveMat = this.isFastMobile
                ? new THREE.MeshLambertMaterial({ color: 0x1f4d34 })
                : new THREE.MeshStandardMaterial({ color: 0x1a422c, roughness: 0.82 });
            const skinMat = this.isFastMobile
                ? new THREE.MeshLambertMaterial({ color: 0xe2b38c })
                : new THREE.MeshStandardMaterial({ color: 0xd9a883, roughness: 0.65 });
            const sightGlow = new THREE.MeshBasicMaterial({ color: 0x22c55e });
            const laserMat = new THREE.MeshBasicMaterial({ color: 0xef4444, transparent: true, opacity: 0.55 });

            // Tactical Right Gloved Hand & Forearm
            const rHand = new THREE.Mesh(new THREE.BoxGeometry(0.072, 0.075, 0.11), gloveMat);
            rHand.position.set(0, -0.055, -0.02);
            const rWrist = new THREE.Mesh(new THREE.BoxGeometry(0.068, 0.068, 0.05), skinMat);
            rWrist.position.set(0, -0.065, 0.05);
            const rSleeve = new THREE.Mesh(new THREE.CylinderGeometry(0.048, 0.058, 0.28, 8), sleeveMat);
            rSleeve.rotation.x = Math.PI / 2.2;
            rSleeve.position.set(0.02, -0.10, 0.18);
            group.add(rHand, rWrist, rSleeve);

            const isMelee = !weaponObj || weaponObj.category === "melee" || !weaponObj.requires_ammo;
            const wid = (weaponObj && weaponObj.id) ? weaponObj.id.toLowerCase() : "knife";

            if (isMelee) {
                const isSword = wid.includes("sword");
                const bladeLen = isSword ? 0.76 : 0.36;
                const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.025, 0.17, 8), polymerMat);
                handle.rotation.x = Math.PI / 2;
                const guard = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.032, 0.028), darkMetal);
                guard.position.set(0, 0, -0.09);
                const blade = new THREE.Mesh(new THREE.BoxGeometry(0.014, 0.052, bladeLen), steelMat);
                blade.position.set(0, 0.01, -0.09 - bladeLen / 2);
                const fuller = new THREE.Mesh(new THREE.BoxGeometry(0.018, 0.012, bladeLen * 0.75), darkMetal);
                fuller.position.set(0, 0.015, -0.09 - bladeLen * 0.42);
                group.add(handle, guard, blade, fuller);
                group.rotation.set(0.22, -0.16, 0.12);
            } else if (wid.includes("pistol") || wid.includes("revolver") || wid.includes("glock") || wid.includes("beretta") || wid.includes("deagle")) {
                // Detailed Tactical Handgun + Support Hand + Tritium Night Sights
                const frame = new THREE.Mesh(new THREE.BoxGeometry(0.054, 0.042, 0.31), polymerMat);
                frame.position.set(0, 0.012, -0.14);
                const slide = new THREE.Mesh(new THREE.BoxGeometry(0.062, 0.056, 0.33), darkMetal);
                slide.position.set(0, 0.052, -0.145);
                const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, 0.36, 10), steelMat);
                barrel.rotation.x = Math.PI / 2;
                barrel.position.set(0, 0.052, -0.17);
                const grip = new THREE.Mesh(new THREE.BoxGeometry(0.052, 0.15, 0.075), polymerMat);
                grip.position.set(0, -0.05, -0.02);
                grip.rotation.x = 0.24;

                // Tritium 3-dot night sights
                const fSight = new THREE.Mesh(new THREE.BoxGeometry(0.01, 0.016, 0.012), sightGlow);
                fSight.position.set(0, 0.086, -0.295);
                const rSightL = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.014, 0.01), sightGlow);
                rSightL.position.set(-0.014, 0.084, 0.005);
                const rSightR = new THREE.Mesh(new THREE.BoxGeometry(0.008, 0.014, 0.01), sightGlow);
                rSightR.position.set(0.014, 0.084, 0.005);

                // Under-barrel laser module
                const laserBox = new THREE.Mesh(new THREE.BoxGeometry(0.036, 0.028, 0.08), darkMetal);
                laserBox.position.set(0, -0.012, -0.24);
                const laserBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.0025, 0.0025, 4.5, 6), laserMat);
                laserBeam.rotation.x = Math.PI / 2;
                laserBeam.position.set(0, -0.012, -2.55);

                group.add(frame, slide, barrel, grip, fSight, rSightL, rSightR, laserBox, laserBeam);
            } else {
                // Detailed Tactical Assault Rifle / SMG / Shotgun / Sniper Rifle
                const isSniper = wid.includes("sniper") || wid.includes("awp") || wid.includes("barrett") || wid.includes("m24");
                const barrelLen = isSniper ? 0.92 : 0.72;

                const upperRec = new THREE.Mesh(new THREE.BoxGeometry(0.074, 0.068, 0.44), darkMetal);
                upperRec.position.set(0, 0.042, -0.18);
                const lowerRec = new THREE.Mesh(new THREE.BoxGeometry(0.068, 0.055, 0.36), polymerMat);
                lowerRec.position.set(0, -0.01, -0.15);

                const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.019, barrelLen, 12), steelMat);
                barrel.rotation.x = Math.PI / 2;
                barrel.position.set(0, 0.042, -0.22 - barrelLen / 2);

                const muzzleBrake = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.022, 0.08, 10), darkMetal);
                muzzleBrake.rotation.x = Math.PI / 2;
                muzzleBrake.position.set(0, 0.042, -0.22 - barrelLen);

                const handguard = new THREE.Mesh(new THREE.BoxGeometry(0.068, 0.072, 0.38), polymerMat);
                handguard.position.set(0, 0.036, -0.45);

                // Left Support Gloved Hand gripping the handguard
                const lHand = new THREE.Mesh(new THREE.BoxGeometry(0.072, 0.072, 0.11), gloveMat);
                lHand.position.set(-0.025, -0.008, -0.42);
                const lSleeve = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.055, 0.32, 8), sleeveMat);
                lSleeve.rotation.x = Math.PI / 2.6;
                lSleeve.rotation.z = -0.35;
                lSleeve.position.set(-0.11, -0.09, -0.24);

                // Curved Tactical Magazine
                const mag = new THREE.Mesh(new THREE.BoxGeometry(0.048, 0.21, 0.088), darkMetal);
                mag.position.set(0, -0.115, -0.23);
                mag.rotation.x = -0.22;

                // Buttstock
                const stock = new THREE.Mesh(new THREE.BoxGeometry(0.058, 0.125, 0.28), polymerMat);
                stock.position.set(0, 0.005, 0.14);

                // Optic (Long Sniper Scope or Holographic Red-Dot)
                const opticRadius = isSniper ? 0.036 : 0.028;
                const opticLen = isSniper ? 0.28 : 0.13;
                const optic = new THREE.Mesh(new THREE.CylinderGeometry(opticRadius, opticRadius, opticLen, 12), darkMetal);
                optic.rotation.x = Math.PI / 2;
                optic.position.set(0, 0.10, -0.17);
                const reticle = new THREE.Mesh(new THREE.SphereGeometry(0.007, 8, 8), sightGlow);
                reticle.position.set(0, 0.10, -0.17 - opticLen / 2);

                // Tactical Red Laser Sight Beam
                const laserBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.002, 0.002, 6.0, 6), laserMat);
                laserBeam.rotation.x = Math.PI / 2;
                laserBeam.position.set(0.036, 0.036, -3.5);

                group.add(upperRec, lowerRec, barrel, muzzleBrake, handguard, lHand, lSleeve, mag, stock, optic, reticle, laserBeam);
            }

            this.fpsGunMesh = group;
            this.fpsRig.add(this.fpsGunMesh);
        },

        spawnShellCasing: function () {
            if (!this.initialized || !this.camera) return;
            const geo = new THREE.CylinderGeometry(0.011, 0.011, 0.042, 8);
            const mat = new THREE.MeshStandardMaterial({ color: 0xfbbf24, metalness: 0.92, roughness: 0.2 });
            const mesh = new THREE.Mesh(geo, mat);

            // Spawn near camera's right ejection port in world space
            const offset = new THREE.Vector3(0.36, -0.18, -0.52);
            offset.applyMatrix4(this.camera.matrixWorld);
            mesh.position.copy(offset);

            const rightDir = new THREE.Vector3(1, 0, 0).applyQuaternion(this.camera.quaternion);
            const vx = rightDir.x * (2.4 + Math.random() * 1.4) + (Math.random() - 0.5) * 0.6;
            const vy = 2.2 + Math.random() * 1.2;
            const vz = rightDir.z * (2.4 + Math.random() * 1.4) + (Math.random() - 0.5) * 0.6;

            this.fxGroup.add(mesh);
            this.shellCasings.push({
                mesh,
                vx,
                vy,
                vz,
                rx: (Math.random() - 0.5) * 25,
                rz: (Math.random() - 0.5) * 25,
                life: 0.85
            });
        },

        spawnMuzzleSmoke: function (wx, wy, wz) {
            if (!this.initialized) return;
            const geo = new THREE.SphereGeometry(0.14, 8, 8);
            const mat = new THREE.MeshBasicMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.38 });
            const puff = new THREE.Mesh(geo, mat);
            puff.position.set(wx, wy, wz);
            this.fxGroup.add(puff);
            this.smokePuffs.push({ mesh: puff, life: 0.45, maxLife: 0.45 });
        },

        triggerLocalFireVFX: function (weaponObj, hitDist, wallHit, wallX, wallY) {
            if (!this.initialized) return;
            const isMelee = !weaponObj || weaponObj.category === "melee" || !weaponObj.requires_ammo;
            if (isMelee) {
                this.meleeSwingPhase = 1.0;
                return;
            }
            this.recoilOffset = 0.15;
            this.recoilPitch = 0.115;

            if (this.fpsMuzzleLight && this.fpsMuzzleFlashMat) {
                this.fpsMuzzleLight.intensity = 4.2;
                this.fpsMuzzleFlashMat.opacity = 0.96;
                this.fpsMuzzleFlash.rotation.z = Math.random() * Math.PI * 2;
            }

            // Eject 3D Brass Shell Casing
            this.spawnShellCasing();

            if (typeof playerState !== "undefined") {
                const startW = gridToWorld(playerState.x, playerState.y);
                const rad = (playerState.angle || 0) * Math.PI / 180.0;
                const fx = Math.round(Math.sin(rad));
                const fy = Math.round(Math.cos(rad));
                const distSteps = hitDist || (wallHit ? Math.max(1, Math.abs(wallX - playerState.x) + Math.abs(wallY - playerState.y)) : (weaponObj.range || 12));
                const endGx = wallHit && wallX !== undefined ? wallX : playerState.x + fx * distSteps;
                const endGy = wallHit && wallY !== undefined ? wallY : playerState.y + fy * distSteps;
                const endW = gridToWorld(endGx, endGy);

                const muzzleX = startW.x + Math.sin(rad) * 0.7;
                const muzzleZ = startW.z - Math.cos(rad) * 0.7;

                this.spawnMuzzleSmoke(muzzleX, 1.98, muzzleZ);
                this.spawnBulletTracer(muzzleX, 1.95, muzzleZ, endW.x, 1.85, endW.z, 0xfff3b0);

                if (wallHit) {
                    this.spawnImpactSparks(endW.x, 1.85, endW.z, 0xfbbf24, 16);
                }
            }
        },

        // =========================================================================
        //  3D SPEC-OPS SOLDIER MODELS (Organic Curved Anatomy, Tactical Vest & 3D Rifle)
        // =========================================================================
        createSoldierModel: function (username, team, isSelf) {
            const root = new THREE.Group();

            const isBravo = team === "bravo";
            //  หน่วยรบพิเศษ (สีเขียวยุทธวิธี) vs  ผู้ก่อการร้าย (สีดำทะมึน/Obsidian Black)
            const teamColor = isBravo ? 0x18181b : 0x16a34a;
            const vestMat = new THREE.MeshStandardMaterial({
                color: teamColor,
                roughness: isBravo ? 0.6 : 0.48,
                metalness: isBravo ? 0.35 : 0.25,
                emissive: isBravo ? 0x09090b : 0x166534,
                emissiveIntensity: isBravo ? 0.3 : 0.55
            });
            const uniformMat = new THREE.MeshStandardMaterial({
                color: isBravo ? 0x09090b : 0x1f2937,
                roughness: 0.85
            });
            const gearMat = new THREE.MeshStandardMaterial({
                color: isBravo ? 0x27272a : 0x0f172a,
                roughness: 0.45,
                metalness: 0.45
            });
            const skinMat = new THREE.MeshStandardMaterial({ color: 0xe2b897, roughness: 0.65 });
            const nvgGlowMat = new THREE.MeshBasicMaterial({ color: isBravo ? 0xf8fafc : 0x4ade80 });
            const beaconMat = new THREE.MeshBasicMaterial({ color: isBravo ? 0xa1a1aa : 0x22c55e });
            const steelMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.85, roughness: 0.25 });

            const bodyPivot = new THREE.Group();
            root.add(bodyPivot);

            // Torso: Athletic V-tapered chest (เอวคอด ไหล่กว้าง โค้งมนได้รูปตามสรีระ ไม่เป็นแท่งกล่องกระดาษ)
            const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.27, 0.98, 16), uniformMat);
            torso.scale.set(1.22, 1.0, 0.72);
            torso.position.y = 1.45;
            torso.castShadow = true;
            bodyPivot.add(torso);

            // Contoured Tactical Plate Carrier (เสื้อเกราะกันกระสุนทรงโค้งแนบสรีระ)
            const vest = new THREE.Mesh(new THREE.CylinderGeometry(0.39, 0.30, 0.68, 16), vestMat);
            vest.scale.set(1.24, 1.0, 0.76);
            vest.position.y = 1.50;
            bodyPivot.add(vest);

            // Tactical Pouches & Rucksack (ซองแม็กกาซีนและเป้สะพายหลังทรงโค้งมน)
            const pouch = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.50, 12), gearMat);
            pouch.rotation.z = Math.PI / 2;
            pouch.position.set(0, 1.30, -0.25);
            const backpack = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.23, 0.62, 14), gearMat);
            backpack.scale.set(1.10, 1.0, 0.60);
            backpack.position.set(0, 1.52, 0.30);
            bodyPivot.add(pouch, backpack);

            // Head, Helmet & NVG Goggles (ศีรษะทรงกลมมนเป็นธรรมชาติ พร้อมหมวกนิรภัยเคฟลาร์และกล้องเล็งกลางคืน)
            const headGroup = new THREE.Group();
            headGroup.position.y = 2.24;

            const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.15, 0.22, 14), uniformMat);
            neck.position.y = -0.16;

            const head = new THREE.Mesh(new THREE.SphereGeometry(0.23, 20, 18), skinMat);
            head.scale.set(0.92, 1.14, 1.0);
            head.position.y = 0.04;

            const helmet = new THREE.Mesh(
                new THREE.SphereGeometry(0.28, 20, 16, 0, Math.PI * 2, 0, Math.PI * 0.58),
                gearMat
            );
            helmet.position.set(0, 0.06, -0.02);

            // Combat IR Beacon on helmet
            const helmetBeacon = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.10, 0.10), beaconMat);
            helmetBeacon.position.set(0.22, 0.22, 0.0);
            helmet.add(helmetBeacon);

            const nvgMount = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.10, 0.12), gearMat);
            nvgMount.position.set(0, 0.06, -0.25);

            const nvgLensL = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.052, 0.14, 12), nvgGlowMat);
            nvgLensL.rotation.x = Math.PI / 2;
            nvgLensL.position.set(-0.085, 0.06, -0.28);

            const nvgLensR = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.052, 0.14, 12), nvgGlowMat);
            nvgLensR.rotation.x = Math.PI / 2;
            nvgLensR.position.set(0.085, 0.06, -0.28);

            headGroup.add(neck, head, helmet, nvgMount, nvgLensL, nvgLensR);
            bodyPivot.add(headGroup);

            // Articulated Arms (กล้ามเนื้อต้นแขน ท่อนแขน ข้อศอก และสนับไหล่ทรงโค้งมน)
            const leftArm = new THREE.Group();
            leftArm.position.set(-0.50, 1.80, 0);

            const lBicep = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.092, 0.42, 14), uniformMat);
            lBicep.position.set(0, -0.21, -0.08);

            const lElbow = new THREE.Mesh(new THREE.SphereGeometry(0.095, 12, 10), gearMat);
            lElbow.position.set(0, -0.42, -0.16);

            const lForearm = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.076, 0.38, 14), uniformMat);
            lForearm.position.set(0, -0.60, -0.24);

            const lShoulderPad = new THREE.Mesh(new THREE.SphereGeometry(0.15, 14, 12), vestMat);
            lShoulderPad.scale.set(1.0, 0.8, 1.0);
            lShoulderPad.position.set(0, -0.04, -0.02);

            const lBeacon = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 0.08), beaconMat);
            lBeacon.position.set(0, 0.09, -0.02);

            leftArm.add(lBicep, lElbow, lForearm, lShoulderPad, lBeacon);
            leftArm.rotation.x = 0.65;

            const rightArm = new THREE.Group();
            rightArm.position.set(0.50, 1.80, 0);

            const rBicep = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.092, 0.42, 14), uniformMat);
            rBicep.position.set(0, -0.21, -0.10);

            const rElbow = new THREE.Mesh(new THREE.SphereGeometry(0.095, 12, 10), gearMat);
            rElbow.position.set(0, -0.42, -0.20);

            const rForearm = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.076, 0.38, 14), uniformMat);
            rForearm.position.set(0, -0.60, -0.30);

            const rShoulderPad = new THREE.Mesh(new THREE.SphereGeometry(0.15, 14, 12), vestMat);
            rShoulderPad.scale.set(1.0, 0.8, 1.0);
            rShoulderPad.position.set(0, -0.04, -0.02);

            const rBeacon = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 0.08), beaconMat);
            rBeacon.position.set(0, 0.09, -0.02);

            rightArm.add(rBicep, rElbow, rForearm, rShoulderPad, rBeacon);
            rightArm.rotation.x = 1.05;

            // 3D Realistic Assault Rifle in Hands (ปืนประจำกายสมจริง มีลำกล้อง แม็กกาซีนโค้ง และกล้องเล็ง)
            const gunGroup = new THREE.Group();
            const gunReceiver = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.14, 0.58), steelMat);
            const gunBarrel = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.024, 0.50, 10), steelMat);
            gunBarrel.rotation.x = Math.PI / 2;
            gunBarrel.position.set(0, 0.02, -0.52);
            const gunMag = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.18, 0.12), gearMat);
            gunMag.rotation.x = 0.24;
            gunMag.position.set(0, -0.14, -0.08);
            const gunStock = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.16, 0.24), gearMat);
            gunStock.position.set(0, -0.02, 0.40);
            const gunOptic = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.14, 10), steelMat);
            gunOptic.rotation.x = Math.PI / 2;
            gunOptic.position.set(0, 0.10, -0.06);
            gunGroup.add(gunReceiver, gunBarrel, gunMag, gunStock, gunOptic);
            gunGroup.position.set(0.36, 1.48, -0.62);
            bodyPivot.add(leftArm, rightArm, gunGroup);

            // Articulated Legs (ต้นขา หัวเข่า และน่องทรงกล้ามเนื้อธรรมชาติ พร้อมรองเท้าคอมแบทโค้งมน)
            const buildLeg = (offsetX) => {
                const legGroup = new THREE.Group();
                legGroup.position.set(offsetX, 0.94, 0);

                const thigh = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.12, 0.50, 14), uniformMat);
                thigh.position.y = -0.25;

                const knee = new THREE.Mesh(new THREE.SphereGeometry(0.125, 14, 12), uniformMat);
                knee.position.y = -0.50;

                const kneePad = new THREE.Mesh(new THREE.SphereGeometry(0.14, 14, 12), gearMat);
                kneePad.scale.set(0.9, 0.9, 0.6);
                kneePad.position.set(0, -0.50, -0.06);

                const calf = new THREE.Mesh(new THREE.CylinderGeometry(0.125, 0.085, 0.46, 14), uniformMat);
                calf.position.y = -0.73;

                // Combat Boot (ข้อเท้า ทรงหัวรองเท้าโค้งมน และพื้นยาง)
                const bootGroup = new THREE.Group();
                const bootAnkle = new THREE.Mesh(new THREE.CylinderGeometry(0.10, 0.09, 0.20, 12), gearMat);
                bootAnkle.position.y = -0.84;
                const bootFoot = new THREE.Mesh(new THREE.SphereGeometry(0.115, 12, 10), gearMat);
                bootFoot.scale.set(0.95, 0.65, 1.45);
                bootFoot.position.set(0, -0.92, -0.08);
                bootGroup.add(bootAnkle, bootFoot);

                legGroup.add(thigh, knee, kneePad, calf, bootGroup);
                return legGroup;
            };

            const leftLeg = buildLeg(-0.20);
            const rightLeg = buildLeg(0.20);
            bodyPivot.add(leftLeg, rightLeg);

            // Downed Medical Ring & Floating Revive Cross Beacon on Ground
            const ringGeo = new THREE.RingGeometry(0.85, 1.24, 32);
            ringGeo.rotateX(-Math.PI / 2);
            const ringMat = new THREE.MeshBasicMaterial({ color: 0xfacc15, side: THREE.DoubleSide, transparent: true, opacity: 0.0 });
            const downedRing = new THREE.Mesh(ringGeo, ringMat);
            downedRing.position.y = 0.07;
            root.add(downedRing);

            const reviveCrossGroup = new THREE.Group();
            const crossMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.9 });
            const crossV = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.64, 0.12), crossMat);
            const crossH = new THREE.Mesh(new THREE.BoxGeometry(0.64, 0.18, 0.12), crossMat);
            reviveCrossGroup.add(crossV, crossH);
            reviveCrossGroup.position.set(0, 1.45, 0);
            reviveCrossGroup.visible = false;
            root.add(reviveCrossGroup);

            // Floating 3D Nameplate & HP Bar Sprite
            const labelCanvas = document.createElement("canvas");
            labelCanvas.width = 256;
            labelCanvas.height = 72;
            const labelTex = new THREE.CanvasTexture(labelCanvas);
            const spriteMat = new THREE.SpriteMaterial({ map: labelTex, transparent: true, depthTest: false });
            const labelSprite = new THREE.Sprite(spriteMat);
            labelSprite.position.set(0, 3.12, 0);
            labelSprite.scale.set(2.85, 0.80, 1);
            if (!isSelf) root.add(labelSprite);

            return {
                username,
                team,
                isSelf,
                root,
                bodyPivot,
                headGroup,
                leftArm,
                rightArm,
                leftLeg,
                rightLeg,
                downedRing,
                reviveCrossGroup,
                reviveCrossMat: crossMat,
                labelCanvas,
                labelTex,
                labelSprite,
                targetX: 0,
                targetZ: 0,
                targetYaw: 0,
                walkCycle: Math.random() * 10,
                recoilTimer: 0,
                lastLabelKey: ""
            };
        },

        updateSoldierLabel: function (soldier, pData) {
            if (soldier.isSelf) return;
            const hp = Math.max(0, pData.hp || 0);
            const maxHp = Math.max(1, pData.max_hp || 1000);
            const waitSec = pData.revive_wait_sec || 0;
            const key = `${pData.username}_${pData.team}_${hp}_${maxHp}_${pData.alive}_${waitSec}`;
            if (soldier.lastLabelKey === key) return;
            soldier.lastLabelKey = key;

            const ctx = soldier.labelCanvas.getContext("2d");
            ctx.clearRect(0, 0, 256, 72);

            const isBravo = pData.team === "bravo";
            ctx.fillStyle = isBravo ? "rgba(9, 9, 11, 0.95)" : "rgba(8, 12, 20, 0.88)";
            ctx.fillRect(8, 6, 240, 58);
            ctx.strokeStyle = isBravo ? "#d4d4d8" : "#22c55e";
            ctx.lineWidth = 2.5;
            ctx.strokeRect(8, 6, 240, 58);

            ctx.font = "bold 19px Sarabun, sans-serif";
            ctx.fillStyle = "#f8fafc";
            ctx.textAlign = "center";
            const teamPrefix = isBravo ? " " : " ";
            const statusIcon = !pData.alive ? (waitSec > 0 ? `⏳${waitSec}s ` : "พร้อมชุบ ") : teamPrefix;
            ctx.fillText(`${statusIcon}${pData.username}`, 128, 30);

            ctx.fillStyle = "#1e293b";
            ctx.fillRect(24, 42, 208, 12);
            const pct = Math.max(0, Math.min(1, hp / maxHp));
            ctx.fillStyle = !pData.alive ? "#64748b" : (isBravo ? "#94a3b8" : "#22c55e");
            ctx.fillRect(24, 42, Math.round(208 * pct), 12);

            soldier.labelTex.needsUpdate = true;
        },

        // =========================================================================
        //  3D TRACKING BEACON & LOOT MODELS
        // =========================================================================
        initTrackerBeacon: function () {
            const group = new THREE.Group();
            const beamGeo = new THREE.CylinderGeometry(0.28, 0.28, 46, 14, 1, true);
            const beamMat = new THREE.MeshBasicMaterial({
                color: 0x00f0ff,
                transparent: true,
                opacity: 0.30,
                side: THREE.DoubleSide,
                blending: THREE.AdditiveBlending
            });
            const beam = new THREE.Mesh(beamGeo, beamMat);
            beam.position.y = 23.0;

            const diamondGeo = new THREE.OctahedronGeometry(0.68, 0);
            const diamondMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
            const diamond = new THREE.Mesh(diamondGeo, diamondMat);
            diamond.position.y = 2.6;

            group.add(beam, diamond);
            group.visible = false;
            this.trackerBeacon = group;
            this.scene.add(group);
        },

        // =========================================================================
        //  3D DETAILED GROUND WEAPON MODEL (Assault Rifle with Barrel, Scope & Stock)
        // =========================================================================
        createGroundWeaponModel: function (it) {
            const root = new THREE.Group();
            const modelGroup = new THREE.Group();
            root.add(modelGroup);

            const lvl = it.lvl || 1;
            const rarityColor = lvl >= 5 ? 0xf59e0b : (lvl >= 3 ? 0xa855f7 : (lvl >= 2 ? 0x38bdf8 : 0x22c55e));
            const steelMat = this.isFastMobile
                ? new THREE.MeshPhongMaterial({ color: 0x94a3b8, specular: 0xe2e8f0, shininess: 60 })
                : new THREE.MeshStandardMaterial({ color: 0x64748b, metalness: 0.45, roughness: 0.30 });
            const receiverMat = this.isFastMobile
                ? new THREE.MeshPhongMaterial({ color: 0x475569, specular: 0x94a3b8, shininess: 45 })
                : new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.42, roughness: 0.36 });
            const polyMat = this.isFastMobile
                ? new THREE.MeshLambertMaterial({ color: 0x1e293b })
                : new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.25, roughness: 0.65 });
            const glowAccentMat = new THREE.MeshStandardMaterial({
                color: rarityColor,
                emissive: rarityColor,
                emissiveIntensity: 0.75,
                roughness: 0.2
            });

            // 1. Receiver (โครงปืนบน-ล่าง)
            const receiver = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.22, 0.78), receiverMat);
            receiver.position.set(0, 0, 0);
            modelGroup.add(receiver);

            // 2. Cylindrical Barrel with Flash Hider (ลำกล้องทรงกระบอกและปลอกลดแสง)
            const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.030, 0.030, 0.75, 12), steelMat);
            barrel.rotation.x = Math.PI / 2;
            barrel.position.set(0, 0.03, -0.74);
            const flashHider = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.036, 0.12, 12), steelMat);
            flashHider.rotation.x = Math.PI / 2;
            flashHider.position.set(0, 0.03, -1.14);
            modelGroup.add(barrel, flashHider);

            // 3. Handguard with Picatinny Top Rail (กระโจมมือและรางติดอุปกรณ์)
            const handguard = new THREE.Mesh(new THREE.CylinderGeometry(0.072, 0.072, 0.52, 12), polyMat);
            handguard.rotation.x = Math.PI / 2;
            handguard.position.set(0, 0.03, -0.58);
            const topRail = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.045, 0.92), steelMat);
            topRail.position.set(0, 0.15, -0.32);
            modelGroup.add(handguard, topRail);

            // 4. Optical Sight (Red Dot Sight / กล้องเล็งโฮโลพร้อมเลนส์เรืองแสง)
            const opticBase = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.11, 0.20), steelMat);
            opticBase.position.set(0, 0.22, -0.10);
            const opticLens = new THREE.Mesh(
                new THREE.CylinderGeometry(0.038, 0.038, 0.02, 12),
                new THREE.MeshBasicMaterial({ color: 0xef4444 })
            );
            opticLens.rotation.x = Math.PI / 2;
            opticLens.position.set(0, 0.22, -0.20);
            modelGroup.add(opticBase, opticLens);

            // 5. Pistol Grip (ด้ามจับปืนเอียงตามสรีระ)
            const grip = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.048, 0.28, 10), polyMat);
            grip.rotation.x = -0.32;
            grip.position.set(0, -0.20, 0.14);
            modelGroup.add(grip);

            // 6. Curved STANAG Magazine (แม็กกาซีนปืนทรงโค้ง เสียบใต้รังเพลิง)
            const magGroup = new THREE.Group();
            const magUpper = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.20, 0.16), polyMat);
            magUpper.position.set(0, -0.18, -0.06);
            const magLower = new THREE.Mesh(new THREE.BoxGeometry(0.070, 0.18, 0.15), polyMat);
            magLower.rotation.x = 0.26;
            magLower.position.set(0, -0.32, -0.10);
            const magGlowBand = new THREE.Mesh(new THREE.BoxGeometry(0.076, 0.03, 0.155), glowAccentMat);
            magGlowBand.position.set(0, -0.26, -0.08);
            magGroup.add(magUpper, magLower, magGlowBand);
            modelGroup.add(magGroup);

            // 7. Tactical Buffer Tube & CTR Stock (พานท้ายปืนยุทธวิธี)
            const bufferTube = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.38, 10), steelMat);
            bufferTube.rotation.x = Math.PI / 2;
            bufferTube.position.set(0, 0.03, 0.54);
            const stock = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.24, 0.30), polyMat);
            stock.position.set(0, -0.04, 0.62);
            modelGroup.add(bufferTube, stock);

            // 8. Ground Aura Halo Ring (วงแหวนเรืองแสงตามระดับความหายากของปืน)
            const ringGeo = new THREE.RingGeometry(0.65, 0.95, 32);
            ringGeo.rotateX(-Math.PI / 2);
            const ringMat = new THREE.MeshBasicMaterial({
                color: rarityColor,
                side: THREE.DoubleSide,
                transparent: true,
                opacity: 0.55
            });
            const haloRing = new THREE.Mesh(ringGeo, ringMat);
            haloRing.position.y = 0.04;
            root.add(haloRing);

            modelGroup.rotation.z = 0.22;
            modelGroup.rotation.x = 0.15;
            modelGroup.scale.set(1.15, 1.15, 1.15);

            return {
                root,
                modelGroup,
                haloRing
            };
        },

        // =========================================================================
        //  3D DETAILED AMMO MAGAZINE MODEL (Curved STANAG with Real Brass Bullets)
        // =========================================================================
        createGroundMagazineModel: function (it) {
            const root = new THREE.Group();
            const modelGroup = new THREE.Group();
            root.add(modelGroup);

            const magBodyMat = new THREE.MeshStandardMaterial({
                color: 0x1e293b,
                metalness: 0.85,
                roughness: 0.32
            });
            const brassMat = new THREE.MeshStandardMaterial({
                color: 0xf59e0b,
                metalness: 0.95,
                roughness: 0.14
            });
            const copperMat = new THREE.MeshStandardMaterial({
                color: 0xb45309,
                metalness: 0.88,
                roughness: 0.25
            });
            const ribMat = new THREE.MeshStandardMaterial({
                color: 0x0f172a,
                metalness: 0.60,
                roughness: 0.45
            });

            // 1. Curved STANAG Magazine Body (แม็กกาซีนทรงโค้งมนสมจริง)
            const upperBody = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.34, 0.28), magBodyMat);
            upperBody.position.set(0, 0.08, 0);

            const lowerBody = new THREE.Mesh(new THREE.BoxGeometry(0.135, 0.30, 0.26), magBodyMat);
            lowerBody.rotation.x = 0.22;
            lowerBody.position.set(0, -0.19, -0.04);

            // Baseplate (แผ่นปิดท้ายก้นแม็กกาซีน)
            const basePlate = new THREE.Mesh(new THREE.BoxGeometry(0.155, 0.05, 0.29), ribMat);
            basePlate.rotation.x = 0.22;
            basePlate.position.set(0, -0.34, -0.07);

            // Grip Ribs (ร่องหยักกันลื่นข้างแม็กกาซีน)
            const ribsGroup = new THREE.Group();
            for (let r = -2; r <= 2; r++) {
                const rib = new THREE.Mesh(new THREE.BoxGeometry(0.146, 0.024, 0.24), ribMat);
                rib.position.set(0, r * 0.055 + 0.08, 0);
                ribsGroup.add(rib);
            }

            // Top Feed Lips (ปากซองกระสุน)
            const feedLipL = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.06, 0.24), magBodyMat);
            feedLipL.position.set(-0.065, 0.27, 0);
            const feedLipR = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.06, 0.24), magBodyMat);
            feedLipR.position.set(0.065, 0.27, 0);

            // 2. REAL 3D BRASS BULLETS WITH COPPER TIPS (ลูกกระสุนปืนทองเหลืองแท้เงาวับพร้อมหัวทองแดง)
            const bulletGroup = new THREE.Group();
            [-0.026, 0.026].forEach((bx, bidx) => {
                const bCasing = new THREE.Mesh(new THREE.CylinderGeometry(0.030, 0.030, 0.20, 14), brassMat);
                bCasing.rotation.x = Math.PI / 2;
                bCasing.position.set(bx, 0.27 + (bidx * 0.016), 0.02);

                const bTip = new THREE.Mesh(new THREE.ConeGeometry(0.030, 0.08, 14), copperMat);
                bTip.rotation.x = -Math.PI / 2;
                bTip.position.set(bx, 0.27 + (bidx * 0.016), -0.12);

                bulletGroup.add(bCasing, bTip);
            });

            modelGroup.add(upperBody, lowerBody, basePlate, ribsGroup, feedLipL, feedLipR, bulletGroup);

            // Ground Halo Ring (แสงเรืองแสงสีทอง/ส้มใต้แม็กกาซีน)
            const ringGeo = new THREE.RingGeometry(0.42, 0.68, 32);
            ringGeo.rotateX(-Math.PI / 2);
            const ringMat = new THREE.MeshBasicMaterial({
                color: 0xfbbf24,
                side: THREE.DoubleSide,
                transparent: true,
                opacity: 0.55
            });
            const haloRing = new THREE.Mesh(ringGeo, ringMat);
            haloRing.position.y = 0.04;
            root.add(haloRing);

            modelGroup.rotation.z = 0.28;
            modelGroup.rotation.x = 0.18;
            modelGroup.scale.set(1.20, 1.20, 1.20);

            return {
                root,
                modelGroup,
                haloRing
            };
        },

        // =========================================================================
        //  3D DETAILED BLOOD BAG / MEDKIT MODEL (Medical Pack with Cross & Crimson Halo)
        // =========================================================================
        createGroundBloodBagModel: function (item) {
            const root = new THREE.Group();
            const modelGroup = new THREE.Group();
            root.add(modelGroup);

            // Red Medical Bag / Pack Body
            const bagMat = new THREE.MeshStandardMaterial({
                color: 0xdc2626,
                roughness: 0.35,
                metalness: 0.15
            });
            const bagGeo = new THREE.BoxGeometry(0.24, 0.32, 0.14);
            const bagMesh = new THREE.Mesh(bagGeo, bagMat);

            // White Cross (Decal on Bag)
            const crossMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
            const crossH = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.04, 0.145), crossMat);
            const crossV = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.12, 0.145), crossMat);

            // Cap / Tube Top
            const capMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.8 });
            const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.08, 12), capMat);
            cap.position.set(0, 0.18, 0);

            modelGroup.add(bagMesh, crossH, crossV, cap);

            // Red / Crimson Halo Ring
            const ringGeo = new THREE.RingGeometry(0.42, 0.68, 32);
            ringGeo.rotateX(-Math.PI / 2);
            const ringMat = new THREE.MeshBasicMaterial({
                color: 0xef4444,
                side: THREE.DoubleSide,
                transparent: true,
                opacity: 0.65
            });
            const haloRing = new THREE.Mesh(ringGeo, ringMat);
            haloRing.position.y = 0.04;
            root.add(haloRing);

            modelGroup.rotation.z = 0.20;
            modelGroup.rotation.x = 0.15;
            modelGroup.scale.set(1.2, 1.2, 1.2);

            return {
                root,
                modelGroup,
                haloRing
            };
        },

        syncGroundLoot: function (items) {
            if (!this.initialized || !Array.isArray(items)) return;
            const activeUids = new Set();

            items.forEach((it) => {
                activeUids.add(it.uid);
                let lootObj = this.lootMeshes.get(it.uid);
                const wPos = gridToWorld(it.x, it.y);
                if (!lootObj) {
                    if (it.type === "weapon") {
                        lootObj = this.createGroundWeaponModel(it);
                    } else if (it.type === "blood_bag") {
                        lootObj = this.createGroundBloodBagModel(it);
                    } else {
                        lootObj = this.createGroundMagazineModel(it);
                    }
                    this.lootGroup.add(lootObj.root);
                    this.lootMeshes.set(it.uid, lootObj);
                }
                lootObj.root.position.set(wPos.x, 0.42, wPos.z);
            });

            for (const [uid, lootObj] of this.lootMeshes.entries()) {
                if (!activeUids.has(uid)) {
                    if (lootObj.root) {
                        this.lootGroup.remove(lootObj.root);
                    } else {
                        this.lootGroup.remove(lootObj);
                    }
                    this.lootMeshes.delete(uid);
                }
            }
        },

        // =========================================================================
        //  3D TARGET PRACTICE DUMMIES (Wood Post, Torso Silhouette, Bullseye Rings & Floating HP)
        // =========================================================================
        syncTargetDummies: function (targets) {
            if (!this.initialized || !Array.isArray(targets) || !this.dummyGroup) return;
            const activeIds = new Set();

            targets.forEach((t) => {
                activeIds.add(t.id);
                let meshObj = this.dummyMeshes.get(t.id);
                const wPos = gridToWorld(t.x, t.y);

                if (!meshObj) {
                    const group = new THREE.Group();

                    // Wooden Post Stand
                    const postGeo = new THREE.CylinderGeometry(0.08, 0.08, 1.8, 8);
                    const postMat = new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.9 });
                    const post = new THREE.Mesh(postGeo, postMat);
                    post.position.y = 0.9;
                    group.add(post);

                    // Torso Board
                    const boardGeo = new THREE.BoxGeometry(0.76, 1.06, 0.08);
                    const boardMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.65 });
                    const board = new THREE.Mesh(boardGeo, boardMat);
                    board.position.y = 1.62;
                    group.add(board);

                    // Red & White Bullseye Rings
                    const outerRing = new THREE.Mesh(
                        new THREE.CylinderGeometry(0.32, 0.32, 0.02, 24),
                        new THREE.MeshBasicMaterial({ color: 0xef4444 })
                    );
                    outerRing.rotation.x = Math.PI / 2;
                    outerRing.position.set(0, 1.62, -0.05);

                    const middleRing = new THREE.Mesh(
                        new THREE.CylinderGeometry(0.20, 0.20, 0.025, 24),
                        new THREE.MeshBasicMaterial({ color: 0xffffff })
                    );
                    middleRing.rotation.x = Math.PI / 2;
                    middleRing.position.set(0, 1.62, -0.055);

                    const bullseye = new THREE.Mesh(
                        new THREE.CylinderGeometry(0.09, 0.09, 0.03, 24),
                        new THREE.MeshBasicMaterial({ color: 0xef4444 })
                    );
                    bullseye.rotation.x = Math.PI / 2;
                    bullseye.position.set(0, 1.62, -0.06);

                    group.add(outerRing, middleRing, bullseye);

                    // Floating 3D Nameplate & HP Bar Sprite
                    const labelCanvas = document.createElement("canvas");
                    labelCanvas.width = 256;
                    labelCanvas.height = 64;
                    const labelTex = new THREE.CanvasTexture(labelCanvas);
                    const labelSprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: labelTex, transparent: true, depthTest: false }));
                    labelSprite.position.set(0, 2.58, 0);
                    labelSprite.scale.set(2.4, 0.6, 1);
                    group.add(labelSprite);

                    group.position.set(wPos.x, 0, wPos.z);
                    this.dummyGroup.add(group);

                    meshObj = {
                        group,
                        labelCanvas,
                        labelTex,
                        lastHp: -1
                    };
                    this.dummyMeshes.set(t.id, meshObj);
                }

                meshObj.group.position.set(wPos.x, 0, wPos.z);

                const hp = Math.max(0, t.hp !== undefined ? t.hp : 400);
                const maxHp = Math.max(1, t.max_hp || 400);
                if (meshObj.lastHp !== hp) {
                    meshObj.lastHp = hp;
                    const ctx = meshObj.labelCanvas.getContext("2d");
                    ctx.clearRect(0, 0, 256, 64);
                    ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
                    ctx.fillRect(8, 4, 240, 56);
                    ctx.strokeStyle = "#f59e0b";
                    ctx.lineWidth = 2.2;
                    ctx.strokeRect(8, 4, 240, 56);

                    ctx.font = "bold 18px Sarabun, sans-serif";
                    ctx.fillStyle = "#fbbf24";
                    ctx.textAlign = "center";
                    ctx.fillText(t.name || "หุ่นซ้อมยิง", 128, 26);

                    ctx.fillStyle = "#334155";
                    ctx.fillRect(24, 36, 208, 12);
                    const pct = Math.max(0, Math.min(1, hp / maxHp));
                    ctx.fillStyle = hp > 0 ? "#22c55e" : "#ef4444";
                    ctx.fillRect(24, 36, Math.round(208 * pct), 12);

                    meshObj.labelTex.needsUpdate = true;
                }
            });

            for (const [id, meshObj] of this.dummyMeshes.entries()) {
                if (!activeIds.has(id)) {
                    this.dummyGroup.remove(meshObj.group);
                    this.dummyMeshes.delete(id);
                }
            }
        },

        // =========================================================================
        //  3D TRANSIENT VFX (Bullet Tracers, Sparks, Casings, Smoke)
        // =========================================================================
        spawnBulletTracer: function (x1, y1, z1, x2, y2, z2, colorHex) {
            if (!this.initialized) return;
            const points = [new THREE.Vector3(x1, y1, z1), new THREE.Vector3(x2, y2, z2)];
            const geo = new THREE.BufferGeometry().setFromPoints(points);
            const mat = new THREE.LineBasicMaterial({
                color: colorHex || 0xfff3b0,
                transparent: true,
                opacity: 0.96
            });
            const line = new THREE.Line(geo, mat);
            this.fxGroup.add(line);
            this.tracers.push({ line, life: 0.15, maxLife: 0.15 });
        },

        spawnImpactSparks: function (wx, wy, wz, colorHex, count) {
            if (!this.initialized) return;
            const num = count || 14;
            const geo = new THREE.BoxGeometry(0.11, 0.11, 0.11);
            const mat = new THREE.MeshBasicMaterial({ color: colorHex || 0xfbbf24, transparent: true, opacity: 1.0 });
            for (let i = 0; i < num; i++) {
                const m = new THREE.Mesh(geo, mat.clone());
                m.position.set(wx, wy, wz);
                const vx = (Math.random() - 0.5) * 9.5;
                const vy = 1.8 + Math.random() * 6.8;
                const vz = (Math.random() - 0.5) * 9.5;
                this.fxGroup.add(m);
                this.particles.push({ mesh: m, vx, vy, vz, life: 0.40 });
            }
        },

        handleSpatialEvent3D: function (d) {
            if (!this.initialized || !d) return;
            if (d.type === "gunshot" && d.x !== undefined && d.y !== undefined) {
                const startW = gridToWorld(d.x, d.y);
                const rad = ((d.angle || 0) * Math.PI) / 180.0;
                const range = d.range || 12;
                const endW = gridToWorld(
                    d.x + Math.round(Math.sin(rad)) * range,
                    d.y + Math.round(Math.cos(rad)) * range
                );
                this.spawnMuzzleSmoke(startW.x, 1.9, startW.z);
                this.spawnBulletTracer(startW.x, 1.85, startW.z, endW.x, 1.85, endW.z, 0xfde047);
                const s = this.soldiers.get(d.actor);
                if (s) s.recoilTimer = 0.18;
            } else if (d.type === "ricochet" && d.x !== undefined && d.y !== undefined) {
                const wPos = gridToWorld(d.x, d.y);
                this.spawnImpactSparks(wPos.x, 1.75, wPos.z, 0xfbbf24, this.isMobileDevice ? 6 : 14);
            } else if ((d.type === "hit" || d.type === "player_damaged" || d.type === "player_downed") && d.x !== undefined && d.y !== undefined) {
                const wPos = gridToWorld(d.x, d.y);
                this.spawnImpactSparks(wPos.x, 1.65, wPos.z, 0xef4444, this.isMobileDevice ? 7 : 16);
            } else if (d.type === "player_revived" && d.x !== undefined && d.y !== undefined) {
                const wPos = gridToWorld(d.x, d.y);
                this.spawnImpactSparks(wPos.x, 1.2, wPos.z, 0x22c55e, this.isMobileDevice ? 10 : 20);
            }
        },

        // =========================================================================
        //  MAIN 60 FPS ANIMATION & INTERPOLATION LOOP
        // =========================================================================
        animate: function () {
            requestAnimationFrame(() => this.animate());
            if (!this.initialized || !this.renderer || !this.scene || !this.camera) return;
            // หยุดเรนเดอร์ 3D ชั่วคราวเมื่อจอถูกซ่อน (เช่น โหมดคนตาบอดบนโทรศัพท์) เพื่อประหยัด CPU/GPU 100%
            if (this.container && this.container.offsetParent === null) return;

            this._frameCount = (this._frameCount || 0) + 1;
            const dt = Math.min(0.1, this.clock.getDelta());
            const elapsed = this.clock.getElapsedTime();

            // 1. Build 3D Map once mapGridCache is populated
            if (!this.mapBuilt && typeof mapGridCache !== "undefined" && mapGridCache.length > 0) {
                this.buildMapFromGrid(mapGridCache);
            }

            // 2. Real-Time Ocean Waves (มือถือใช้ GPU Bump Scroll ลื่นๆ 0% CPU; คอมพิวเตอร์อัปเดตคลื่น vertex ทุก 2 เฟรม)
            if (this.waterMesh) {
                if (!this.isMobileDevice && this.waterBaseY && (this._frameCount % 2 === 0)) {
                    const posAttr = this.waterMesh.geometry.attributes.position;
                    for (let i = 0; i < posAttr.count; i++) {
                        const wx = posAttr.getX(i);
                        const wz = posAttr.getZ(i);
                        const wave = Math.sin(wx * 0.08 + elapsed * 2.0) * 0.16 + Math.cos(wz * 0.07 + elapsed * 1.6) * 0.14;
                        posAttr.setY(i, this.waterBaseY[i] + wave);
                    }
                    posAttr.needsUpdate = true;
                }
                if (this.waterMesh.material && this.waterMesh.material.bumpMap) {
                    this.waterMesh.material.bumpMap.offset.x = elapsed * 0.03;
                    this.waterMesh.material.bumpMap.offset.y = elapsed * 0.02;
                }
            }

            // 3. Interpolate Local Player Camera & FPS Viewmodel
            const curPlayerState = window.playerState || (typeof playerState !== "undefined" ? playerState : null);
            if (curPlayerState) {
                const targetW = gridToWorld(curPlayerState.x, curPlayerState.y);
                const targetYaw = gameAngleToRad(curPlayerState.angle);

                if (this.lastGridX === null) {
                    this.camPos.x = targetW.x;
                    this.camPos.z = targetW.z;
                    this.camYaw = targetYaw;
                    this.lastGridX = curPlayerState.x;
                    this.lastGridY = curPlayerState.y;
                } else if (this.lastGridX !== curPlayerState.x || this.lastGridY !== curPlayerState.y) {
                    this.localMovingTimer = 0.26;
                    this.lastGridX = curPlayerState.x;
                    this.lastGridY = curPlayerState.y;
                }

                const posLerp = 1.0 - Math.exp(-8.8 * dt);
                const yawLerp = 1.0 - Math.exp(-15.0 * dt);
                this.camPos.x += (targetW.x - this.camPos.x) * posLerp;
                this.camPos.z += (targetW.z - this.camPos.z) * posLerp;
                this.camYaw = lerpAngleRad(this.camYaw, targetYaw, yawLerp);
                const effectiveYaw = this.camYaw + (this.lookDragYawOffset || 0);

                if (this.localMovingTimer > 0) {
                    this.localMovingTimer = Math.max(0, this.localMovingTimer - dt);
                    this.walkBobPhase += dt * 15.0;
                } else {
                    this.walkBobPhase += dt * 1.9;
                }

                const isAlive = curPlayerState.alive !== false && (curPlayerState.hp || 0) > 0;
                const bobY = this.localMovingTimer > 0 ? Math.sin(this.walkBobPhase) * 0.065 : Math.sin(this.walkBobPhase) * 0.012;
                const bobX = this.localMovingTimer > 0 ? Math.cos(this.walkBobPhase * 0.5) * 0.04 : 0;

                if (curPlayerState.is_spectator) {
                    const specState = window.spectatorViewState || null;
                    const specMode = (specState && specState.mode) || "free";
                    const specCamView = (specState && specState.cameraView) || "tps";
                    if (this.fpsRig) this.fpsRig.visible = false;
                    if (this.selfSoldier) this.selfSoldier.root.visible = false;

                    if (specMode === "follow" && specCamView === "fps") {
                        // มุมมองสายตาของตัวละครที่กำลังจ้องติดตาม (FPS POV)
                        const list = window.otherPlayers || [];
                        const targetP = (specState && specState.followTarget)
                            ? list.find((p) => p && p.username === specState.followTarget)
                            : null;
                        const targetAlive = !targetP || (targetP.alive !== false && (targetP.hp || 0) > 0);
                        const eyeY = targetAlive ? 2.25 : 0.55;
                        this.camera.position.set(this.camPos.x, eyeY, this.camPos.z);
                        this.camera.rotation.order = "YXZ";
                        this.camera.rotation.y = effectiveYaw;
                        this.camera.rotation.x = targetAlive ? 0 : 0.22;
                        this.camera.rotation.z = targetAlive ? 0 : -0.25;
                    } else if (specMode === "follow" && specCamView === "tps") {
                        // มุมมองบุคคลที่ 3 ด้านหลังตัวละครที่กำลังจ้องติดตาม (TPS Follow)
                        const backDist = 6.8;
                        const camX = this.camPos.x + Math.sin(effectiveYaw) * backDist;
                        const camZ = this.camPos.z + Math.cos(effectiveYaw) * backDist;
                        this.camera.position.set(camX, 4.7, camZ);
                        this.camera.lookAt(this.camPos.x, 1.8, this.camPos.z);
                    } else {
                        // กล้องโดรนมุมสูง / กล้องอิสระ แพนและหันทิศตามพิกัดผู้ชมอย่างนุ่มนวล
                        const backDist = 11.5;
                        const camX = this.camPos.x + Math.sin(effectiveYaw) * backDist;
                        const camZ = this.camPos.z + Math.cos(effectiveYaw) * backDist;
                        this.camera.position.set(camX, 13.8, camZ);
                        this.camera.lookAt(this.camPos.x, 1.2, this.camPos.z);
                    }
                } else if (this.cameraMode === "fps") {
                    const baseEyeY = isAlive ? 2.25 : 0.48;
                    this.camera.position.set(this.camPos.x, baseEyeY + bobY, this.camPos.z);
                    this.camera.rotation.order = "YXZ";
                    this.camera.rotation.y = effectiveYaw;
                    this.camera.rotation.x = (isAlive ? 0 : 0.25) + this.recoilPitch;
                    this.camera.rotation.z = isAlive ? 0 : -0.35;
                    if (this.fpsRig) this.fpsRig.visible = isAlive;
                    if (this.selfSoldier) this.selfSoldier.root.visible = false;
                } else {
                    const backDist = 6.8;
                    const camX = this.camPos.x + Math.sin(effectiveYaw) * backDist;
                    const camZ = this.camPos.z + Math.cos(effectiveYaw) * backDist;
                    this.camera.position.set(camX, 4.6, camZ);
                    this.camera.lookAt(this.camPos.x, 1.8, this.camPos.z);
                    if (this.fpsRig) this.fpsRig.visible = false;

                    if (!this.selfSoldier) {
                        this.selfSoldier = this.createSoldierModel(curPlayerState.username || "Operator", curPlayerState.team || "alpha", true);
                        this.soldiersGroup.add(this.selfSoldier.root);
                    }
                    this.selfSoldier.root.visible = true;
                    this.selfSoldier.root.position.set(this.camPos.x, 0, this.camPos.z);
                    this.selfSoldier.root.rotation.y = effectiveYaw;
                    this.selfSoldier.bodyPivot.rotation.x = isAlive ? 0 : -Math.PI / 2;
                    this.selfSoldier.bodyPivot.position.y = isAlive ? 0 : 0.25;
                    const swing = this.localMovingTimer > 0 ? Math.sin(this.walkBobPhase) * 0.65 : 0;
                    this.selfSoldier.leftLeg.rotation.x = swing;
                    this.selfSoldier.rightLeg.rotation.x = -swing;
                }

                // Update FPS Weapon Model & Animations
                const curW = typeof getCurrentWeapon === "function" ? getCurrentWeapon() : null;
                this.rebuildFPSWeaponModel(curW);

                if (this.fpsRig) {
                    this.recoilOffset = Math.max(0, this.recoilOffset - dt * 0.85);
                    this.recoilPitch = Math.max(0, this.recoilPitch - dt * 0.75);
                    if (this.meleeSwingPhase > 0) {
                        this.meleeSwingPhase = Math.max(0, this.meleeSwingPhase - dt * 4.5);
                    }

                    const isReloading = !!curPlayerState.is_reloading;
                    const reloadTilt = isReloading ? -0.58 : 0;
                    const reloadDrop = isReloading ? -0.15 : 0;
                    const swingAngle = Math.sin(this.meleeSwingPhase * Math.PI) * 0.95;

                    this.fpsRig.position.set(
                        0.30 + bobX * 0.5 - swingAngle * 0.18,
                        -0.27 + bobY * 0.5 + reloadDrop,
                        -0.56 + this.recoilOffset - swingAngle * 0.15
                    );
                    this.fpsRig.rotation.set(reloadTilt - swingAngle * 0.6, swingAngle * 0.4, isReloading ? 0.38 : 0);
                }

                if (this.fpsMuzzleLight && this.fpsMuzzleLight.intensity > 0) {
                    this.fpsMuzzleLight.intensity = Math.max(0, this.fpsMuzzleLight.intensity - dt * 32.0);
                    if (this.fpsMuzzleFlashMat) {
                        this.fpsMuzzleFlashMat.opacity = Math.max(0, this.fpsMuzzleFlashMat.opacity - dt * 13.0);
                    }
                }
            }

            // 4. Sync & Animate Other Players & Bots (60 FPS Walk Cycle, Breathing, Aiming, Downed)
            const currentOtherPlayers = window.otherPlayers || (typeof otherPlayers !== "undefined" && Array.isArray(otherPlayers) ? otherPlayers : []);
            const activeSpecState = (curPlayerState && curPlayerState.is_spectator && window.spectatorViewState) ? window.spectatorViewState : null;
            if (Array.isArray(currentOtherPlayers)) {
                const seenNames = new Set();
                currentOtherPlayers.forEach((p) => {
                    seenNames.add(p.username);
                    let s = this.soldiers.get(p.username);
                    const wPos = gridToWorld(p.x, p.y);
                    const tYaw = gameAngleToRad(p.angle);

                    if (!s) {
                        s = this.createSoldierModel(p.username, p.team, false);
                        s.root.position.set(wPos.x, 0, wPos.z);
                        s.root.rotation.y = tYaw;
                        this.soldiersGroup.add(s.root);
                        this.soldiers.set(p.username, s);
                    }

                    // ซ่อนโมเดลตัวละครที่กำลังจ้องแบบ FPS เพื่อไม่ให้บังกล้อง และคืนการมองเห็นทันทีเมื่อเปลี่ยนมุมหรือสลับคน
                    const hideForSpecFps = Boolean(
                        activeSpecState &&
                        activeSpecState.mode === "follow" &&
                        activeSpecState.cameraView === "fps" &&
                        activeSpecState.followTarget === p.username
                    );
                    s.root.visible = !hideForSpecFps;

                    s.targetX = wPos.x;
                    s.targetZ = wPos.z;
                    s.targetYaw = tYaw;

                    const dx = s.targetX - s.root.position.x;
                    const dz = s.targetZ - s.root.position.z;
                    const moveDist = Math.hypot(dx, dz);

                    const npcPosLerp = 1.0 - Math.exp(-8.5 * dt);
                    const npcYawLerp = 1.0 - Math.exp(-12.0 * dt);
                    s.root.position.x += dx * npcPosLerp;
                    s.root.position.z += dz * npcPosLerp;
                    s.root.rotation.y = lerpAngleRad(s.root.rotation.y, s.targetYaw, npcYawLerp);

                    if (p.alive) {
                        s.bodyPivot.rotation.x = 0;
                        s.downedRing.material.opacity = 0;
                        if (s.reviveCrossGroup) s.reviveCrossGroup.visible = false;

                        if (moveDist > 0.08) {
                            s.walkCycle += dt * 14.5;
                            const legSwing = Math.sin(s.walkCycle) * 0.72;
                            const strideBob = Math.abs(Math.sin(s.walkCycle)) * 0.065;
                            s.bodyPivot.position.y = strideBob;
                            s.leftLeg.rotation.x = legSwing;
                            s.rightLeg.rotation.x = -legSwing;
                            s.leftArm.rotation.x = 0.65 - legSwing * 0.32;
                        } else {
                            s.bodyPivot.position.y = Math.sin(elapsed * 2.5 + s.walkCycle) * 0.018;
                            s.leftLeg.rotation.x *= 0.85;
                            s.rightLeg.rotation.x *= 0.85;
                            s.leftArm.rotation.x += (0.65 - s.leftArm.rotation.x) * Math.min(1, dt * 8);
                        }

                        if (s.recoilTimer > 0) {
                            s.recoilTimer = Math.max(0, s.recoilTimer - dt);
                            s.rightArm.rotation.x = 1.32;
                        } else {
                            s.rightArm.rotation.x = 1.05;
                        }
                    } else {
                        s.bodyPivot.rotation.x = -Math.PI / 2;
                        s.bodyPivot.position.y = 0.25;
                        s.leftLeg.rotation.x = 0;
                        s.rightLeg.rotation.x = 0;
                        const myTeam = curPlayerState ? curPlayerState.team : "alpha";
                        if (p.team === myTeam || (curPlayerState && curPlayerState.is_spectator)) {
                            const ready = (p.revive_wait_sec || 0) <= 0;
                            const ringHex = ready ? 0x22c55e : 0xfacc15;
                            s.downedRing.material.color.setHex(ringHex);
                            s.downedRing.material.opacity = 0.50 + Math.sin(elapsed * 5.2) * 0.28;
                            const ringPulse = 1.0 + Math.sin(elapsed * 4.5) * 0.09;
                            s.downedRing.scale.set(ringPulse, ringPulse, 1);
                            if (s.reviveCrossGroup) {
                                s.reviveCrossGroup.visible = true;
                                s.reviveCrossGroup.rotation.y = elapsed * 2.6;
                                s.reviveCrossGroup.position.y = 1.35 + Math.sin(elapsed * 4.0) * 0.16;
                                if (s.reviveCrossMat) {
                                    s.reviveCrossMat.color.setHex(ready ? 0x4ade80 : 0x38bdf8);
                                }
                            }
                        } else {
                            s.downedRing.material.opacity = 0;
                            if (s.reviveCrossGroup) s.reviveCrossGroup.visible = false;
                        }
                    }

                    // Fair Play Inclusive Rule: ซ่อนป้ายชื่อ/HP ศัตรูที่อยู่หลังกำแพง (เห็นเฉพาะเพื่อนร่วมทีมหรือศัตรูที่อยู่ในแนวสายตา/เพิ่งยิง)
                    if (s.labelSprite && !s.isSelf) {
                        const myTeam = curPlayerState ? curPlayerState.team : "alpha";
                        const isAlly = (p.team === myTeam) || (curPlayerState && curPlayerState.is_spectator);
                        if (isAlly) {
                            s.labelSprite.visible = true;
                        } else if (typeof window.isEnemyVisibleFairPlay === "function") {
                            s.labelSprite.visible = window.isEnemyVisibleFairPlay(p);
                        } else {
                            s.labelSprite.visible = true;
                        }
                    }

                    this.updateSoldierLabel(s, p);
                });

                for (const [uname, s] of this.soldiers.entries()) {
                    if (!seenNames.has(uname)) {
                        this.soldiersGroup.remove(s.root);
                        this.soldiers.delete(uname);
                    }
                }
            }

            // 5. Sync & Animate Ground Loot + Target Dummies (ลดความถี่การ Sync เป็น ~5 Hz เพื่อไม่ให้กิน CPU มือถือ 60 รอบ/วิ)
            const shouldSyncWorldProps = (elapsed - (this._lastLootSyncAt || -1) >= 0.20);
            if (shouldSyncWorldProps) {
                this._lastLootSyncAt = elapsed;
            }
            const currentGroundItems = window.groundItems || (typeof groundItems !== "undefined" && Array.isArray(groundItems) ? groundItems : []);
            if (Array.isArray(currentGroundItems)) {
                if (shouldSyncWorldProps) {
                    this.syncGroundLoot(currentGroundItems);
                }
                if (!this.isMobileDevice || (this._frameCount % 2 === 0)) {
                    for (const lootObj of this.lootMeshes.values()) {
                        if (lootObj.modelGroup) {
                            lootObj.modelGroup.rotation.y = elapsed * 1.6;
                            lootObj.modelGroup.position.y = 0.46 + Math.sin(elapsed * 3.0 + (lootObj.root ? lootObj.root.position.x : 0)) * 0.09;
                            if (lootObj.haloRing) {
                                const pulse = 1.0 + Math.sin(elapsed * 4.2) * 0.10;
                                lootObj.haloRing.scale.set(pulse, pulse, 1);
                            }
                        } else if (lootObj.position) {
                            lootObj.rotation.y = elapsed * 1.8;
                            lootObj.position.y = 0.45 + Math.sin(elapsed * 3.2 + lootObj.position.x) * 0.12;
                        }
                    }
                }
            }

            // 6. Sync Target Practice Dummies (หุ่นฝึกซ้อมยุทธวิธี 3 มิติ พร้อมวงเป้าและหลอด HP)
            const currentTargets = window.worldTargets || (typeof worldTargets !== "undefined" && Array.isArray(worldTargets) ? worldTargets : []);
            if (Array.isArray(currentTargets) && shouldSyncWorldProps) {
                this.syncTargetDummies(currentTargets);
            }

            // 6. Update 3D Tracking Beacon Pillar
            if (this.trackerBeacon) {
                if (typeof trackedTarget !== "undefined" && trackedTarget && typeof resolveTrackedCoords === "function") {
                    const coords = resolveTrackedCoords(trackedTarget);
                    if (coords) {
                        const tPos = gridToWorld(coords.x, coords.y);
                        this.trackerBeacon.visible = true;
                        this.trackerBeacon.position.set(tPos.x, 0, tPos.z);
                        this.trackerBeacon.rotation.y = elapsed * 2.2;
                    } else {
                        this.trackerBeacon.visible = false;
                    }
                } else {
                    this.trackerBeacon.visible = false;
                }
            }

            // 7. Update Transient Bullet Tracers, Sparks, Brass Shell Casings & Muzzle Smoke
            for (let i = this.tracers.length - 1; i >= 0; i--) {
                const tr = this.tracers[i];
                tr.life -= dt;
                if (tr.life <= 0) {
                    this.fxGroup.remove(tr.line);
                    this.tracers.splice(i, 1);
                } else {
                    tr.line.material.opacity = tr.life / tr.maxLife;
                }
            }

            for (let i = this.particles.length - 1; i >= 0; i--) {
                const pt = this.particles[i];
                pt.life -= dt;
                if (pt.life <= 0) {
                    this.fxGroup.remove(pt.mesh);
                    this.particles.splice(i, 1);
                } else {
                    pt.mesh.position.x += pt.vx * dt;
                    pt.mesh.position.y += pt.vy * dt;
                    pt.mesh.position.z += pt.vz * dt;
                    pt.vy -= 18.0 * dt;
                    pt.mesh.material.opacity = pt.life / 0.40;
                }
            }

            for (let i = this.shellCasings.length - 1; i >= 0; i--) {
                const sc = this.shellCasings[i];
                sc.life -= dt;
                if (sc.life <= 0) {
                    this.fxGroup.remove(sc.mesh);
                    this.shellCasings.splice(i, 1);
                } else {
                    sc.mesh.position.x += sc.vx * dt;
                    sc.mesh.position.y += sc.vy * dt;
                    sc.mesh.position.z += sc.vz * dt;
                    sc.vy -= 16.5 * dt;
                    sc.mesh.rotation.x += sc.rx * dt;
                    sc.mesh.rotation.z += sc.rz * dt;
                    if (sc.mesh.position.y < 0.05) {
                        sc.mesh.position.y = 0.05;
                        sc.vy = Math.abs(sc.vy) * 0.35;
                        sc.vx *= 0.6;
                        sc.vz *= 0.6;
                    }
                }
            }

            for (let i = this.smokePuffs.length - 1; i >= 0; i--) {
                const sm = this.smokePuffs[i];
                sm.life -= dt;
                if (sm.life <= 0) {
                    this.fxGroup.remove(sm.mesh);
                    this.smokePuffs.splice(i, 1);
                } else {
                    sm.mesh.position.y += dt * 1.1;
                    const s = 1.0 + (1.0 - sm.life / sm.maxLife) * 2.2;
                    sm.mesh.scale.set(s, s, s);
                    sm.mesh.material.opacity = (sm.life / sm.maxLife) * 0.35;
                }
            }

            this.renderer.render(this.scene, this.camera);
        }
    };

    window.Tactical3DRenderer = Tactical3DRenderer;
})();
