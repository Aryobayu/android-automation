# ARCHITECTURE UPGRADE PLAN: Production-Ready Autonomous Mobile QA Agent

## PROJECT STRUCTURE ANALYSIS

### Current Structure (Key Modules)
```
modules/
├── perception.py          # UI perception (XML parsing via uiautomator2)
├── browser.py             # Chrome CDP automation
├── device.py              # ADB device layer
├── browser.py             # Chrome CDP automation
├── perception.py          # UI perception (XML parsing)
├── device.py              # ADB device layer
├── actions.py             # High-level actions (tap, swipe, type)
├── perception.py          # UI perception
├── chrome_advanced.py     # Chrome CDP skills
├── skills/
│   ├── qa.py             # qa.smoke, qa.logcat
│   ├── mihon.py          # mihon-specific QA skill
│   ├── base.py           # Skill context & registry
│   └── chrome_advanced.py (8 skills)
├── memory.py              # SQLite memory for runs/leads
├── config.py              # Pydantic settings
├── config.yaml            # Configuration
├── device.py              # ADB device layer
├── browser.py             # Chrome CDP automation
└── skills/
    ├── base.py           # Skill registry
    ├── qa.py             # qa.smoke, qa.logcat
    └── mihon.py          # mihon-specific skills
```

---

## ARCHITECTURE UPGRADE PLAN (4 PRIORITIES)

---

## 1. HYBRID PERCEPTION ENGINE (XML + Vision Fallback)

### Goal
- Extract UI hierarchy from XML (Appium/uiautomator2) → concise summary of interactive elements
- Text model (Nemotron-3-Ultra) for action planning using UI Tree
- Vision model ONLY when: (a) element not in XML, (b) click/self-healing failure, (c) Verifier phase

### Files to Create/Modify:

#### 1. NEW: `modules/perception_hybrid.py` (NEW MODULE)
- Hybrid perception engine combining XML parsing + Vision fallback
- Extracts interactive elements from XML (resource-id, text, content-desc, bounds, clickable)
- Token-efficient summary for LLM planner
- Vision fallback trigger logic

#### 2. MODIFY: `modules/perception.py` 
- Refactor to use new hybrid engine
- Add `extract_ui_tree()` method returning token-efficient summary
- Add `capture_screenshot()` for vision fallback

#### 3. MODIFY: `modules/skills/qa.py` (qa.mihon skill)
- Update to use hybrid perception
- Add `use_vision` config support

#### 3. Update `modules/skills/qa.py` (qa.mihon skill)
- Add `use_vision` config support (`auto | always | never`)
- Update planner to use hybrid perception

#### 4. Update `config.yaml` - Add perception config section

---

## 2. SELF-HEALING EXECUTION CACHE (SQLite/JSON)

### Goal
- Cache successful selector/coordinate per `step_id` from YAML
- On self-healing failure → save fixed selector to cache
- Next run: direct cache lookup (zero-token fast path)

### Files to Create/Modify:

#### 1. NEW: `modules/memory_cache.py` (NEW MODULE)
- SQLite-based cache: `step_id` → `{selector, coordinates, success_count, last_used}`
- `get_selector(step_id)` → returns cached selector or None
- `record_success(step_id, selector)` / `record_failure(step_id, selector)`
- `get_fallback_selectors(step_id)` → returns fallback list ordered by success rate

#### 2. MODIFY: `modules/skills/qa.py` (qa.mihon skill)
- Integrate cache lookup before LLM self-healing call
- On self-healing success → save to cache
- On cache hit → skip LLM call (zero-token fast path)

#### 3. Update `config.yaml` - Add cache config section

---

## 3. BACKGROUND LOGCAT & ANOMALY MONITOR

### Goal
- Background `adb logcat` monitoring during test session
- Filter for target package
- Capture: Fatal Exception, ANR, critical errors
- Include in Verifier payload + HTML Report (dedicated section)

### Files to Create/Modify:

#### 1. NEW: `modules/logcat_monitor.py` (NEW MODULE)
- Background thread: `adb logcat -T 1 -s <package>:*`
- Filter patterns: `FATAL EXCEPTION`, `ANR in <package>`, `CRASH`, `Exception`
- Thread-safe queue for log entries
- `get_captured_logs()` → returns captured entries

#### 2. MODIFY: `modules/skills/qa.py` (qa.mihon)
- Start logcat monitor at test start
- Pass captured logs to Verifier payload
- Include in HTML report (dedicated "Logcat Anomalies" section)

#### 2. Update `modules/skills/qa.py` (qa.mihon)
- Start logcat monitor at test start
- Pass captured logs to Verifier payload
- Include in HTML report (dedicated "Logcat Anomalies" section)

---

## 4. PARALLEL DEVICE RUNNER & YAML CONFIG

### Goal
- Parallel multi-device execution via `asyncio`
- Auto-assign: `udid`, `systemPort` (Appium), output folder per device
- YAML config: `use_vision: auto|always|never`, `retry_limit`

### Files to Create/Modify:

#### 1. NEW: `modules/parallel_runner.py` (NEW MODULE)
- `ParallelRunner` class with `asyncio` support
- Auto-assign: `udid`, `systemPort` (Appium), output dir per device
- `run_parallel(devices: list[DeviceConfig], test_plan: TestPlan) -> List[TestResult]`

#### 2. NEW: `modules/runner_config.py` (NEW MODULE)
- Pydantic models for parallel runner config
- YAML schema: `use_vision: auto|always|never`, `retry_limit`, `max_parallel`

#### 2. Update `config.yaml` - Add parallel runner config section

#### 3. Update `agent.py` - Add parallel runner command

---

## IMPLEMENTATION ORDER (DEPENDENCY-AWARE)

### Phase 1: Foundation (Week 1)
1. **Perception Hybrid Engine** (NEW `perception_hybrid.py` + modify `perception.py`)
2. **Selector Self-Healing Cache** (`memory_cache.py` + qa.py integration)

### Week 2:
3. Background Logcat Monitor
4. Parallel Device Runner + YAML config updates

### Integration & Testing
- Integration testing across all 4 modules
- Update `config.yaml` with all new sections
- Update `requirements.txt` with new dependencies
- Run full test suite

---

## FILE CREATION/MODIFICATION SUMMARY

### NEW FILES (6):
1. `modules/perception_hybrid.py` - Hybrid Perception Engine
2. `modules/memory_cache.py` - Self-Healing Cache (SQLite)
3. `modules/logcat_monitor.py` - Background Logcat Monitor
4. `modules/parallel_runner.py` - Parallel Device Runner
5. `modules/runner_config.py` - Pydantic config models
5. `requirements.txt` updates

### MODIFIED FILES:
1. `modules/perception.py` - Add hybrid engine integration
2. `modules/skills/qa.py` - Hybrid perception + cache + logcat integration
3. `modules/skills/qa.py` - Add logcat monitor integration
4. `config.yaml` - Add all new config sections
5. `requirements.txt` / `pyproject.toml` - New dependencies

---

## DEPENDENCIES TO ADD (requirements.txt)
```
# Vision/ML
opencv-python-headless>=4.8.0
pillow>=10.0.0

# Database
aiosqlite>=0.19.0

# Async/Parallel
asyncio-throttle>=1.0.0

# Vision/ML (if using local models)
# torch>=2.0.0  # optional, for local vision models
# transformers>=4.30.0  # optional

# Config
pydantic>=2.5.0
pyyaml>=6.0.1
```

---

## IMPLEMENTATION ORDER (DEPENDENCY-AWARE)

### Phase 1 (Week 1): Foundation
1. ✅ `modules/perception_hybrid.py` - Hybrid Perception Engine
2. ✅ `modules/perception.py` - Integrate hybrid engine
3. ✅ `modules/memory_cache.py` - SQLite cache
4. ✅ `modules/skills/qa.py` - Integrate cache + hybrid perception

### Week 2:
3. `modules/logcat_monitor.py` - Background logcat monitor
4. `modules/skills/qa.py` - Integrate logcat monitor
5. `modules/parallel_runner.py` + `modules/runner_config.py`
5. Update `config.yaml` with all new sections
6. Update `requirements.txt` / `pyproject.toml`

### Testing & Integration
- Run existing tests: `pytest tests/ -v`
- Test new modules in isolation
- Integration test: full QA run with all 4 features
- Update `config.yaml` with all new sections
- Update `requirements.txt` / `pyproject.toml`

---

## CONFIG.YAML NEW SECTIONS TO ADD

```yaml
# Hybrid Perception Engine
perception:
  mode: hybrid  # xml_only | hybrid | vision_only
  xml_summary_max_tokens: 2000
  vision_fallback_triggers:
    - element_not_found
    - click_failure
    - verifier_phase
  vision_model: nemotron-3-ultra  # or local model

# Self-Healing Cache
selector_cache:
  enabled: true
  db_path: "selector_cache.sqlite"
  max_entries: 10000
  ttl_days: 30

# Logcat Monitor
logcat_monitor:
  enabled: true
  buffer_size: 10000
  filters:
    - "FATAL EXCEPTION"
    - "ANR in"
    - "CRASH"
    - "Exception"

# Parallel Runner
parallel_runner:
  enabled: true
  max_parallel: 4
  default_system_port_base: 4723
  device_configs:
    - udid: "192.168.1.3:41711"
      system_port: 4723
      output_dir: "runs/device_1"
  use_vision: "auto"  # auto | always | never
  retry_limit: 3
```

---

## NEXT STEPS

1. **Start with Phase 1**: Create `modules/perception_hybrid.py` and integrate with `perception.py`
2. Then `memory_cache.py` + integrate with `qa.py`
3. Then logcat monitor + parallel runner
4. Update config.yaml and requirements.txt
5. Run full test suite

---

Shall I start implementing **Phase 1: Hybrid Perception Engine + Self-Healing Cache**?
