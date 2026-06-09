"""
Streams & Algorithms – stream-based cards with input, output, computations, and notes.
EEG computations use FFT/Welch for band power; compatible with mock data (EEG.AF3, etc.).
"""
import math
from flask import Flask, render_template, request, jsonify

try:
    import numpy as np
    _HAS_NUMPY = True
except ImportError:
    _HAS_NUMPY = False

app = Flask(__name__)

# Four streams. Load algorithms from Excel later (one sheet per stream).
STREAMS = [
    {"id": "eye-tracking", "name": "Eye Tracking"},
    {"id": "kinematics", "name": "Kinematics"},
    {"id": "eeg", "name": "EEG"},
    {"id": "systems", "name": "Systems"},
]

# Algorithms per stream. Structure: id, title, short_name, definition, unit, computations, notes, input_notes.
# Eye Tracking metrics from your sheet (Metric + Algorithm Name, Input, Output, Computations, Notes).
STREAM_ALGORITHMS = {
    "eye-tracking": [
        # Saccades
        {
            "id": "saccades-latency",
            "title": "Saccades: Latency",
            "short_name": "Latency",
            "definition": "Saccades",
            "unit": "ms",
            "computations": "T_lat = t_onset − t_stimulus (Eq 1). t_onset when angular velocity > 45°/s.",
            "notes": "Saccade latency. Used to assess brainstem and cerebellar integrity.",
            "input_notes": "t_onset, t_stimulus (ms) — e.g. 250, 0",
        },
        {
            "id": "saccades-peak-velocity",
            "title": "Saccades: Peak Velocity",
            "short_name": "Peak Velocity",
            "definition": "Saccades",
            "unit": "deg/s",
            "computations": "V_peak = max(√(θ̇_h² + θ̇_v²)) (Eq 2). Main sequence: V_peak ≈ K·(Amplitude)^C.",
            "notes": "Measures the speed of the saccade.",
            "input_notes": "θ̇_h, θ̇_v (deg/s) — e.g. 100, 50  or single value — e.g. 112",
        },
        {
            "id": "saccades-duration",
            "title": "Saccades: Duration",
            "short_name": "Duration",
            "definition": "Saccades",
            "unit": "ms",
            "computations": "Duration of eye movements in msec.",
            "notes": "",
            "input_notes": "Comma-separated gaze x,y or timestamps — e.g. 100,200, 105,198",
        },
        {
            "id": "saccades-amplitude",
            "title": "Saccades: Endpoint error (Dysmetria)",
            "short_name": "Amplitude / ε",
            "definition": "Saccades",
            "unit": "degrees",
            "computations": "ε = |θ_target − θ_eye(t_end + 50 ms)| (Eq 3). Target range < 1°–2°.",
            "notes": "Endpoint error. Used to assess brainstem and cerebellar integrity.",
            "input_notes": "θ_target, θ_eye (deg) — e.g. 10, 9.5",
        },
        {
            "id": "saccades-number",
            "title": "Saccades: Number of saccades",
            "short_name": "Number of saccades",
            "definition": "Saccades",
            "unit": "count",
            "computations": "Count of detected saccades.",
            "notes": "",
            "input_notes": "Comma-separated gaze x,y — e.g. 100,200, 110,195",
        },
        {
            "id": "saccades-area",
            "title": "Saccades: Area of saccade",
            "short_name": "Area of saccade",
            "definition": "Saccades",
            "unit": "",
            "computations": "Area covered by the saccade.",
            "notes": "",
            "input_notes": "Comma-separated gaze x,y (area) — e.g. 100,200, 102,201",
        },
        # Fixation
        {
            "id": "fixation-latency",
            "title": "Fixation: Latency",
            "short_name": "Latency",
            "definition": "Fixation",
            "unit": "ms",
            "computations": "Time to first fixation.",
            "notes": "Difference between 20–40 ms fixation and 50–100 ms saccade.",
            "input_notes": "Gaze x,y or timestamps — e.g. 100,200, 150,205",
        },
        {
            "id": "fixation-duration",
            "title": "Fixation: Duration",
            "short_name": "Duration",
            "definition": "Fixation",
            "unit": "ms",
            "computations": "Duration of fixation.",
            "notes": "",
            "input_notes": "Gaze x,y (deg) — e.g. 0.5, 0.3, 0.6, 0.2",
        },
        {
            "id": "fixation-area",
            "title": "Fixation: Area of fixation (BCEA)",
            "short_name": "Area of fixation",
            "definition": "Fixation",
            "unit": "deg²",
            "computations": "BCEA = 2π σ_h σ_v √(1−ρ²) · χ²_P (Eq 4). σ_h,σ_v = std of H/V position; ρ = correlation; χ² for 95% ≈ 5.991. Target <1 deg².",
            "notes": "Bivariate Contour Ellipse Area. Lower BCEA = better stability.",
            "input_notes": "σ_h, σ_v, ρ, χ²_P (e.g. 0.5, 0.5, 0, 5.991)",
        },
        {
            "id": "fixation-number",
            "title": "Fixation: Number of fixations",
            "short_name": "Number of fixations",
            "definition": "Fixation",
            "unit": "count",
            "computations": "Count of detected fixations.",
            "notes": "",
            "input_notes": "Gaze x,y — e.g. 100,200, 102,198",
        },
        # Smooth Pursuit
        {
            "id": "smooth-pursuit-on-off",
            "title": "Smooth Pursuit: On/Off",
            "short_name": "On/Off",
            "definition": "Smooth Pursuit",
            "unit": "",
            "computations": "Onset and offset of smooth pursuit.",
            "notes": "",
            "input_notes": "Gaze x,y, timestamps — e.g. 0,0, 50,2, 100,5",
        },
        {
            "id": "smooth-pursuit-mean-deviation",
            "title": "Smooth Pursuit: Mean deviation (Retinal slip)",
            "short_name": "Mean deviation",
            "definition": "Smooth Pursuit",
            "unit": "deg/s",
            "computations": "Eslip(t) = |V_target(t) − V_eye(t)| (Eq 6). High mean/RMS triggers adaptive slowing.",
            "notes": "Absolute difference between target and eye velocity.",
            "input_notes": "V_target, V_eye (deg/s) — e.g. 20, 18",
        },
        {
            "id": "smooth-pursuit-velocity-gain",
            "title": "Smooth Pursuit: Velocity gain",
            "short_name": "Velocity gain",
            "definition": "Smooth Pursuit",
            "unit": "",
            "computations": "Gsp = V_eye / V_target (Eq 5). Target Gsp ≈ 1.0 at <1 Hz.",
            "notes": "Quality of visual tracking. Used to measure pursuit performance.",
            "input_notes": "V_eye, V_target (deg/s) — e.g. 18, 20",
        },
        {
            "id": "smooth-pursuit-acceleration",
            "title": "Smooth Pursuit: Acceleration",
            "short_name": "Acceleration",
            "definition": "Smooth Pursuit",
            "unit": "",
            "computations": "Acceleration during smooth pursuit.",
            "notes": "",
            "input_notes": "Gaze x,y, timestamps — e.g. 0,0, 10,1, 20,2",
        },
        # Pupil dilation
        {
            "id": "pupil-max",
            "title": "Pupil dilation: Max pupil size",
            "short_name": "Max pupil size",
            "definition": "Pupil dilation",
            "unit": "mm",
            "computations": "Max value of pupil size over a time period.",
            "notes": "",
            "input_notes": "Pupil diameter (mm) — e.g. 3.2, 3.5, 3.8",
        },
        {
            "id": "pupil-avg",
            "title": "Pupil dilation: Avg pupil size",
            "short_name": "Avg pupil size",
            "definition": "Pupil dilation",
            "unit": "mm",
            "computations": "Average pupil size over a time period.",
            "notes": "",
            "input_notes": "Pupil diameter (mm) — e.g. 3.2, 3.5, 3.4",
        },
        {
            "id": "pupil-min",
            "title": "Pupil dilation: Min pupil size",
            "short_name": "Min pupil size",
            "definition": "Pupil dilation",
            "unit": "mm",
            "computations": "Min value of pupil size over a time period.",
            "notes": "",
            "input_notes": "Pupil diameter (mm) — e.g. 3.0, 3.2, 3.1",
        },
        {
            "id": "pupil-baseline",
            "title": "Pupil dilation: Baseline pupil size",
            "short_name": "Baseline pupil size",
            "definition": "Pupil dilation",
            "unit": "mm",
            "computations": "Baseline pupil size.",
            "notes": "",
            "input_notes": "Baseline pupil (mm) — e.g. 3.2",
        },
        {
            "id": "pupil-variability",
            "title": "Pupil dilation: Pupil size variability",
            "short_name": "Pupil size variability",
            "definition": "Pupil dilation",
            "unit": "",
            "computations": "Variability of pupil size over time.",
            "notes": "",
            "input_notes": "Pupil diameters (mm) — e.g. 3.2, 3.5, 3.1, 3.4",
        },
        # Blinks
        {
            "id": "blinks",
            "title": "Blinks",
            "short_name": "Blinks",
            "definition": "Blinks",
            "unit": "%",
            "computations": "Percentage of blinks relative to total time.",
            "notes": "Percentage of blinks relative to total time.",
            "input_notes": "Blink count, total time (s) — e.g. 5, 60",
        },
        # Gaze
        {
            "id": "gaze",
            "title": "Gaze",
            "short_name": "Gaze",
            "definition": "Gaze",
            "unit": "pixel",
            "computations": "Gaze position and metrics.",
            "notes": "",
            "input_notes": "Gaze x, y (pixel) — e.g. 512, 384",
        },
        # Eye movements
        {
            "id": "eye-movements",
            "title": "Eye movements",
            "short_name": "Eye movements",
            "definition": "Eye movements",
            "unit": "",
            "computations": "General eye movement metrics.",
            "notes": "n/a",
            "input_notes": "Gaze x,y, timestamps — e.g. 100,200, 105,198",
        },
        # EyeTR
        {
            "id": "eyetr-tracking-ratio",
            "title": "EyeTR: Tracking ratio",
            "short_name": "Tracking ratio",
            "definition": "EyeTR",
            "unit": "%",
            "computations": "Percentage of valid tracking time.",
            "notes": "",
            "input_notes": "Gaze x,y, timestamps — e.g. 100,200, 105,198",
        },
        {
            "id": "eyetr-sample-rate",
            "title": "EyeTR: Sample rate",
            "short_name": "Sample rate",
            "definition": "EyeTR",
            "unit": "Hz",
            "computations": "Effective sampling rate of eye tracker.",
            "notes": "",
            "input_notes": "Timestamps or sample indices — e.g. 0, 8, 16, 24 (ms)",
        },
        {
            "id": "eyetr-data-quality",
            "title": "EyeTR: Data quality",
            "short_name": "Data quality",
            "definition": "EyeTR",
            "unit": "",
            "computations": "Quality index of recorded eye data.",
            "notes": "",
            "input_notes": "Gaze x,y, pupil (mm) — e.g. 100,200, 3.2",
        },
        # Eye/V
        {
            "id": "eye-v-velocity",
            "title": "Eye/V: Velocity",
            "short_name": "Velocity",
            "definition": "Eye/V",
            "unit": "deg/s",
            "computations": "Eye velocity metrics.",
            "notes": "",
            "input_notes": "Gaze x,y or eye position — e.g. 0.5, 0.3, 0.6, 0.2",
        },
        {
            "id": "eye-v-angular",
            "title": "Eye/V: Angular velocity",
            "short_name": "Angular velocity",
            "definition": "Eye/V",
            "unit": "radians/s",
            "computations": "Angular velocity of eye movement.",
            "notes": "",
            "input_notes": "Eye position (deg) — e.g. 0, 5, 10, 15",
        },
        # Eye/V/R
        {
            "id": "eye-v-r-ratio",
            "title": "Eye/V/R: VOR Gain",
            "short_name": "Ratio",
            "definition": "Eye/V/R",
            "unit": "",
            "computations": "Gain_VOR = Σ|V_eye| / Σ|V_head| or slope(V_eye,V_head)/−1 (Eq 7). V_head from gyroscope. Target ≈ 1.0 ± 0.1.",
            "notes": "Vestibulo-ocular reflex. Gaze stability during head motion.",
            "input_notes": "Σ|V_eye|, Σ|V_head| (e.g. 100, 100)",
        },
        {
            "id": "eye-v-r-response",
            "title": "Eye/V/R: Response",
            "short_name": "Response",
            "definition": "Eye/V/R",
            "unit": "ms",
            "computations": "Response time or latency.",
            "notes": "",
            "input_notes": "Gaze x,y, event_onset (ms) — e.g. 100,200, 50",
        },
        # Composite
        {
            "id": "composite-index",
            "title": "Composite: Index",
            "short_name": "Index",
            "definition": "Composite",
            "unit": "",
            "computations": "Composite index from multiple eye metrics.",
            "notes": "",
            "input_notes": "Comma-separated metric values — e.g. 0.8, 1.2, 0.9",
        },
        {
            "id": "composite-score",
            "title": "Composite: Score",
            "short_name": "Score",
            "definition": "Composite",
            "unit": "",
            "computations": "Aggregate score across metrics.",
            "notes": "",
            "input_notes": "Comma-separated scores — e.g. 0.7, 0.9, 0.85",
        },
        # Additional (to reach 34)
        {
            "id": "saccades-direction",
            "title": "Saccades: Direction",
            "short_name": "Direction",
            "definition": "Saccades",
            "unit": "degrees",
            "computations": "Direction of saccade (angle).",
            "notes": "",
            "input_notes": "Gaze x,y (deg) — e.g. 0.5, 0.3, 0.6, 0.2",
        },
        {
            "id": "fixation-dispersion",
            "title": "Fixation: Dispersion",
            "short_name": "Dispersion",
            "definition": "Fixation",
            "unit": "degrees",
            "computations": "Dispersion of fixation points.",
            "notes": "",
            "input_notes": "Gaze x,y — e.g. 100,200, 102,198",
        },
        {
            "id": "pupil-dilation-change",
            "title": "Pupil dilation: Change",
            "short_name": "Pupil size change",
            "definition": "Pupil dilation",
            "unit": "mm",
            "computations": "Change in pupil size from baseline.",
            "notes": "",
            "input_notes": "Baseline (mm), current (mm) — e.g. 3.2, 4.0",
        },
    ],
    "kinematics": [
        # 29 metrics with computations, units, and notes (like Systems stream)
        {"id": "head-speed", "title": "Head speed", "short_name": "Head speed", "definition": "Head Kinematics", "unit": "mm/s", "computations": "Derivative of head displacement; magnitude of head velocity vector.", "notes": "Peak head speed. Reflects movement speed of the head. Can be used in conjunction with gaze metrics.", "input_notes": "Head x,y,z (mm) or time series — e.g. 0,0,0, 10,0,0, 20,1,0"},
        {"id": "head-acceleration", "title": "Head acceleration", "short_name": "Head acceleration", "definition": "Head Kinematics", "unit": "mm/s²", "computations": "Derivative of head velocity; rate of change of head speed.", "notes": "Reflects control and stability of head movement. Often analyzed in different phases of movement.", "input_notes": "Head velocity (mm/s) — e.g. 0, 50, 100, 80"},
        {"id": "head-trunk-coupling", "title": "Head trunk coupling", "short_name": "Head trunk coupling", "definition": "Head Kinematics", "unit": "degrees", "computations": "Angle between head and trunk orientation vectors; coupling coefficient from relative motion.", "notes": "Indicates head stability and coordination with trunk. Important for postural control.", "input_notes": "Head_angle, trunk_angle (deg) — e.g. 10, 5"},
        {"id": "foot-floor-contact-ratio", "title": "Foot-floor contact time ratio", "short_name": "Foot-floor contact time ratio", "definition": "Kinematics", "unit": "%", "computations": "Contact time / total gait cycle time × 100; or ratio of double support to stride time.", "notes": "Used to assess loading and symmetry. Compare left vs right side.", "input_notes": "Contact_time (s), stride_time (s) — e.g. 0.3, 1.0"},
        {"id": "trunk-angle-range", "title": "Trunk angle range", "short_name": "Trunk angle range", "definition": "Kinematics", "unit": "degrees", "computations": "Range of trunk angle (e.g. flexion/extension, lateral bend) over task or gait cycle.", "notes": "Reflects trunk mobility and postural strategy. Correlates with age and neurological conditions.", "input_notes": "Trunk angles (deg) — e.g. 5, 10, 8, 12, 6"},
        {"id": "trunk-velocity", "title": "Trunk velocity", "short_name": "Trunk velocity", "definition": "Kinematics", "unit": "deg/s", "computations": "Derivative of trunk angle; angular velocity of trunk segment.", "notes": "Reflects speed of postural adjustment. Consider in relation to arm swing and gait.", "input_notes": "Trunk angle time series (deg) — e.g. 0, 2, 5, 3, 1"},
        {"id": "posture", "title": "Posture", "short_name": "Posture", "definition": "Balance", "unit": "mm or deg", "computations": "RMS_sway = √((1/N)·Σ(x_i − x̄)²) (Eq 10). x = COP or trunk angle.", "notes": "Postural sway RMS (mCTSIB). Used to assess postural control.", "input_notes": "COP or trunk samples (mm/deg) — e.g. 1, 2, 1.5, 0.5, 1"},
        {"id": "sway-area", "title": "Sway area", "short_name": "Sway area", "definition": "Balance", "unit": "mm²", "computations": "Area of ellipse fitted to COP trajectory; or 95% confidence ellipse area.", "notes": "Area covered by COP trajectory. Higher values indicate poorer balance. Correlates with fall risk.", "input_notes": "COP x,y (mm) — e.g. 0,0, 2,1, 1,3, 0,0"},
        {"id": "sway-path-length", "title": "Sway path length", "short_name": "Sway path length", "definition": "Balance", "unit": "mm", "computations": "Total path length of COP over time; sum of consecutive COP displacements.", "notes": "Indicates amount of postural correction. Used to assess postural control.", "input_notes": "COP x,y (mm) — e.g. 0,0, 5,2, 10,1"},
        {"id": "sway-velocity", "title": "Sway velocity", "short_name": "Sway velocity", "definition": "Balance", "unit": "mm/s", "computations": "Sway path length / time; or mean speed of COP movement.", "notes": "Reflects activity of balance control. Often reported as mean or RMS.", "input_notes": "COP x,y (mm), time (s) — e.g. 0,0, 10,5, 20,8"},
        {"id": "cop-path-length", "title": "COP path length", "short_name": "COP path length", "definition": "Balance", "unit": "cm", "computations": "Cumulative distance traveled by COP over trial duration.", "notes": "Total path length of COP. Higher values can indicate less stable balance.", "input_notes": "Path length (cm), time (s) — e.g. 50, 30"},
        {"id": "cop-speed", "title": "COP speed", "short_name": "COP speed", "definition": "Balance", "unit": "cm/s", "computations": "COP path length / time; or instantaneous COP velocity magnitude.", "notes": "Velocity of COP. Reflects balance system activity.", "input_notes": "Path length (cm), time (s) — e.g. 45, 30"},
        {"id": "cop-max-displacement", "title": "COP max displacement", "short_name": "COP max displacement", "definition": "Balance", "unit": "mm", "computations": "Maximum distance of COP from origin (or reference point); max(sqrt(x² + y²)).", "notes": "Maximum distance of COP from origin. Higher values indicate poorer balance.", "input_notes": "COP x,y (mm) — e.g. 0,0, 5,2, 3,4"},
        {"id": "cop-com-angle", "title": "COP-COM angle", "short_name": "COP-COM angle", "definition": "Balance", "unit": "degrees", "computations": "Angle between COP-to-COM vector and vertical (or reference axis).", "notes": "Relates COP to center of mass. Used to assess postural strategy.", "input_notes": "COP_x, COP_y, COM_x, COM_y (mm) — e.g. 0,0, 2,1"},
        {"id": "cop-com-distance", "title": "COP-COM distance", "short_name": "COP-COM distance", "definition": "Balance", "unit": "mm", "computations": "Horizontal (or 2D) distance between COP and center of mass.", "notes": "Separation of COP and COM. Important for stability and fall risk.", "input_notes": "COP_x,y, COM_x,y (mm) — e.g. 0,0, 1,0"},
        {"id": "stride-length", "title": "Stride length", "short_name": "Stride length", "definition": "Gait", "unit": "cm", "computations": "Distance from heel strike of one foot to next heel strike of same foot; 2 × step length in symmetric gait.", "notes": "Distance covered by one full stride. Important for mobility assessment.", "input_notes": "Heel_strike positions (cm) — e.g. 0, 80, 160"},
        {"id": "stride-width", "title": "Stride width", "short_name": "Stride width", "definition": "Gait", "unit": "cm", "computations": "Lateral distance between feet (e.g. between heel or ankle markers) during stride.", "notes": "Base of support width. Higher values can indicate cautious gait or balance concern.", "input_notes": "Left_x, right_x (cm) — e.g. 10, 12"},
        {"id": "step-length", "title": "Step length", "short_name": "Step length", "definition": "Gait", "unit": "cm", "computations": "Distance from heel strike of one foot to heel strike of opposite foot.", "notes": "Distance per step. Related to fall risk and mobility. Compare left vs right for symmetry.", "input_notes": "Heel positions (cm) — e.g. 0, 75, 150, 10"},
        {"id": "step-width", "title": "Step width", "short_name": "Step width", "definition": "Gait", "unit": "cm", "computations": "Lateral distance between consecutive foot placements.", "notes": "Step width variability or mean. Related to balance and stability.", "input_notes": "Step positions (cm) — e.g. 40, 42, 38"},
        {"id": "stride-time", "title": "Stride time", "short_name": "Stride time", "definition": "Gait", "unit": "s", "computations": "Time from heel strike to next heel strike of same foot.", "notes": "Duration of one stride. Inverse relationship with cadence.", "input_notes": "Stride_time (s) — e.g. 1.0, 1.05, 0.98"},
        {"id": "step-time", "title": "Step time", "short_name": "Step time", "definition": "Gait", "unit": "s", "computations": "Time from heel strike of one foot to heel strike of opposite foot.", "notes": "Duration of one step. Symmetry in step time is important for efficiency and stability.", "input_notes": "Step times (s) — e.g. 0.5, 0.52, 0.48"},
        {"id": "cadence", "title": "Cadence", "short_name": "Cadence", "definition": "Gait", "unit": "steps/min", "computations": "Cadence = (steps × 60) / time (s), or 60 / step_time.", "notes": "Steps per minute. Typical range ~100–120 in adults.", "input_notes": "Steps, time (s) — e.g. 30, 30"},
        {"id": "walking-speed", "title": "Walking speed", "short_name": "Walking speed", "definition": "Gait", "unit": "m/s", "computations": "Gait speed = Distance / time (m/s).", "notes": "Average speed during gait. Important for mobility and fall risk.", "input_notes": "Distance (m), time (s) — e.g. 25, 30"},
        {"id": "double-support-time", "title": "Double support time", "short_name": "Double support time", "definition": "Gait", "unit": "%", "computations": "Time with both feet on ground / stride time × 100.", "notes": "Percentage of stride in double support. Higher in cautious or impaired gait.", "input_notes": "Double_support (s), stride_time (s) — e.g. 0.2, 1.0"},
        {"id": "single-support-time", "title": "Single support time", "short_name": "Single support time", "definition": "Gait", "unit": "%", "computations": "Time on one foot / stride time × 100.", "notes": "Percentage of stride on single leg. Symmetry between legs is important.", "input_notes": "Single_support (s), stride_time (s) — e.g. 0.4, 1.0"},
        {"id": "stance-phase", "title": "Stance phase", "short_name": "Stance phase", "definition": "Gait", "unit": "%", "computations": "Stance time / stride time × 100; typically ~60% of stride.", "notes": "Portion of gait cycle with foot in contact with ground. Used to assess gait pattern.", "input_notes": "Stance_time (s), stride_time (s) — e.g. 0.6, 1.0"},
        {"id": "swing-phase", "title": "Swing phase", "short_name": "Swing phase", "definition": "Gait", "unit": "%", "computations": "Swing time / stride time × 100; typically ~40% of stride.", "notes": "Portion of gait cycle with foot in the air. Symmetry in gait is important for efficiency and stability.", "input_notes": "Swing_time (s), stride_time (s) — e.g. 0.4, 1.0"},
        {"id": "loading-response", "title": "Loading response", "short_name": "Loading response", "definition": "Gait", "unit": "%", "computations": "Duration of loading response sub-phase (initial double support) / stride time × 100.", "notes": "First part of stance: weight transfer onto limb. Often analyzed for asymmetry.", "input_notes": "Loading_time (s), stride_time (s) — e.g. 0.1, 1.0"},
        {"id": "mid-stance", "title": "Mid-stance", "short_name": "Mid-stance", "definition": "Gait", "unit": "%", "computations": "Duration of mid-stance sub-phase (single limb support) / stride time × 100.", "notes": "Middle of stance with full body weight on one leg. Higher values can indicate greater stability.", "input_notes": "Mid_stance_time (s), stride_time (s) — e.g. 0.35, 1.0"},
        {"id": "balance-romberg", "title": "Romberg ratio", "short_name": "Romberg ratio", "definition": "Balance", "unit": "", "computations": "Ratio_Romberg = Sway (Eyes Closed) / Sway (Eyes Open) (Eq 11). Alert if > 2.0.", "notes": "Sensory weighting. >2 suggests vestibular or proprioceptive deficit.", "input_notes": "Sway_eyes_closed, Sway_eyes_open"},
        {"id": "gait-symmetry", "title": "Gait symmetry index", "short_name": "Gait symmetry index", "definition": "Gait", "unit": "%", "computations": "SI = (|XL − XR| / (0.5·(XL+XR))) × 100% (Eq 12). Target SI < 5%.", "notes": "Detects unilateral weakness or limping. Compare left vs right.", "input_notes": "XL, XR (e.g. left and right step time or length)"},
    ],
    "systems": [
        {
            "id": "average-power-load",
            "title": "Average Power Load",
            "short_name": "Average Power Load",
            "definition": "Performance",
            "unit": "%",
            "computations": "Sum of Raw Power Load",
            "notes": "Mean power during 20s window. Raw: P_Mean",
            "input_notes": "Power values (W or %) — e.g. 50, 60, 55, 58",
        },
        {
            "id": "orthogonal-work",
            "title": "ORTHOGONAL WORK",
            "short_name": "ORTHOGONAL WORK",
            "definition": "Physiology",
            "unit": "J",
            "computations": "Orthogonal Power * N.frames",
            "notes": "Power in two planes. Raw: P_Orthog",
            "input_notes": "Orthogonal_power (W), N_frames — e.g. 25, 120",
        },
        {
            "id": "cumulative-work-done",
            "title": "Cumulative work done",
            "short_name": "Cumulative work done",
            "definition": "Load",
            "unit": "L",
            "computations": "Cum sum",
            "notes": "Cumulative work done. Raw: P_Cum",
            "input_notes": "Work per sample (J) — e.g. 10, 12, 11, 9, 13",
        },
        {
            "id": "online-thermal-budget",
            "title": "Online Thermal Budget",
            "short_name": "Online Thermal Budget",
            "definition": "Trends",
            "unit": "S",
            "computations": "20s.mean",
            "notes": "Online thermal budget. Raw: T_Online",
            "input_notes": "Thermal values, time (s) — e.g. 0.5, 0.6, 0.55, 30",
        },
    ],
    "eeg": [
        {
            "id": "eeg-amplitude-rms",
            "title": "EEG amplitude (RMS)",
            "short_name": "Amplitude RMS",
            "definition": "EEG",
            "unit": "µV",
            "computations": "Root mean square: RMS = √((1/N)·Σ x_i²). Method: FFT or time-domain.",
            "notes": "Brain state monitoring. Artifact sensitivity.",
            "input_notes": "Full row (14 values): time_stamp, FS, I1, I2, I3, I4, O1, O2, ACC_X, ACC_Y, ACC_Z, GYRO_X, GYRO_Y, GYRO_Z — only I1..O2 used",
        },
        {
            "id": "eeg-delta-power",
            "title": "EEG Delta power",
            "short_name": "Delta (0.5–4 Hz)",
            "definition": "EEG frequency",
            "unit": "µV²/Hz",
            "computations": "Power in 0.5–4 Hz band. Method: FFT or Welch's method; window size, overlap, frequency range.",
            "notes": "Power spectral density. Brain state monitoring.",
            "input_notes": "One row (14 values) or 8+ samples (µV), optional fs first",
        },
        {
            "id": "eeg-theta-power",
            "title": "EEG Theta power",
            "short_name": "Theta (4–8 Hz)",
            "definition": "EEG frequency",
            "unit": "µV²/Hz",
            "computations": "Power in 4–8 Hz band. Method: FFT, Welch's method.",
            "notes": "Cognitive performance, drowsiness.",
            "input_notes": "One row (14 values) or 8+ samples (µV), optional fs first",
        },
        {
            "id": "eeg-alpha-power",
            "title": "EEG Alpha power",
            "short_name": "Alpha (8–13 Hz)",
            "definition": "EEG frequency",
            "unit": "µV²/Hz",
            "computations": "Power in 8–13 Hz band. Method: FFT, Welch's method.",
            "notes": "Relaxation, peak alpha frequency. Individual variability.",
            "input_notes": "One row (14 values) or 8+ samples (µV), optional fs first",
        },
        {
            "id": "eeg-beta-power",
            "title": "EEG Beta power",
            "short_name": "Beta (13–30 Hz)",
            "definition": "EEG frequency",
            "unit": "µV²/Hz",
            "computations": "Power in 13–30 Hz band. Method: FFT, Welch's method.",
            "notes": "Alertness, engagement. Cognitive assessment.",
            "input_notes": "One row (14 values) or 8+ samples (µV), optional fs first",
        },
        {
            "id": "eeg-gamma-power",
            "title": "EEG Gamma power",
            "short_name": "Gamma (30–100 Hz)",
            "definition": "EEG frequency",
            "unit": "µV²/Hz",
            "computations": "Power in 30–100 Hz band. Method: FFT, Welch's method.",
            "notes": "High-frequency activity. Noise susceptibility.",
            "input_notes": "One row (14 values) or 8+ samples (µV), optional fs first",
        },
        {
            "id": "eeg-relative-power",
            "title": "EEG Relative power",
            "short_name": "Relative power",
            "definition": "EEG spectrum",
            "unit": "%",
            "computations": "Band power / Total power × 100. Method: FFT, Welch's method.",
            "notes": "Normalized band contribution. Application: stress, fatigue.",
            "input_notes": "Band_power, Total_power (from I1..O2) — e.g. 5.76, 7.38",
        },
        {
            "id": "eeg-engagement-index",
            "title": "Attention/Engagement index",
            "short_name": "I_eng",
            "definition": "EEG neuro-state",
            "unit": "—",
            "computations": "I_eng = P_beta / (P_alpha + P_theta). If I_eng drops below threshold → Focus Cue.",
            "notes": "Real-time neuroadaptive control. Cognitive performance.",
            "input_notes": "P_beta, P_alpha, P_theta (order: 1st, 2nd, 3rd) — e.g. 1.2, 5.76, 0.8",
        },
        {
            "id": "eeg-faa",
            "title": "Frontal Alpha Asymmetry",
            "short_name": "FAA",
            "definition": "EEG neuro-state",
            "unit": "—",
            "computations": "FAA = ln(P_alpha_F4) − ln(P_alpha_F3). F3/F4 = left/right frontal.",
            "notes": "Emotional valence, approach/withdrawal. Interpretation challenges.",
            "input_notes": "P_alpha_F4, P_alpha_F3 (e.g. I4, I3) — e.g. 1.2, 5.76",
        },
        {
            "id": "eeg-psd",
            "title": "Power Spectral Density",
            "short_name": "PSD",
            "definition": "EEG spectrum",
            "unit": "µV²/Hz",
            "computations": "Welch's method or FFT. Output: frequency spectrum.",
            "notes": "Brain state monitoring. Parameters: window size, overlap.",
            "input_notes": "One row (14 values) or 8+ samples (µV), optional fs first",
        },
        {
            "id": "eeg-spectral-centroid",
            "title": "Spectral centroid",
            "short_name": "Spectral centroid",
            "definition": "EEG features",
            "unit": "Hz",
            "computations": "Centroid of power spectrum. Method: FFT.",
            "notes": "Spectral shape. Time-domain / frequency analysis.",
            "input_notes": "One row (14 values) or 8+ samples (µV), optional fs first",
        },
        {
            "id": "eeg-p300-latency",
            "title": "P300 latency",
            "short_name": "P300 latency",
            "definition": "ERP",
            "unit": "ms",
            "computations": "Peak latency of P300 component. Method: Epoching, averaging, peak detection.",
            "notes": "Cognitive performance assessment. Event-related potential.",
            "input_notes": "Latency (ms) — e.g. 300",
        },
        {
            "id": "eeg-n200-amplitude",
            "title": "N200 amplitude",
            "short_name": "N200 amplitude",
            "definition": "ERP",
            "unit": "µV",
            "computations": "Amplitude of N200 component. Method: Epoching, averaging, peak detection.",
            "notes": "Event-related potential. Cognitive assessment.",
            "input_notes": "Amplitude (µV) — e.g. −2.5",
        },
        {
            "id": "eeg-contact-quality",
            "title": "Contact quality (per channel)",
            "short_name": "CQ",
            "definition": "EEG quality",
            "unit": "0–4 or %",
            "computations": "Per-channel contact quality (e.g. CQ.AF3, CQ.F7). From device.",
            "notes": "Use CQ columns from mock data. Low = good contact.",
            "input_notes": "CQ value(s) 0–4 per channel (if available) — e.g. 0, 1, 0, 2",
        },
    ],


}

# Ensure every stream has a list (even if empty)
for s in STREAMS:
    sid = s["id"]
    if sid not in STREAM_ALGORITHMS:
        STREAM_ALGORITHMS[sid] = []


def _parse_number(value):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, "Enter a value"
    try:
        return float(value), None
    except (TypeError, ValueError):
        return None, "Invalid number"


def _parse_numbers(value):
    """Parse comma-separated numbers. Accepts plain numbers or key=value (uses value). Returns (list, None) or (None, error_message)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, "Enter values"
    parts = [p.strip() for p in str(value).split(",") if p.strip()]
    if not parts:
        return None, "Enter at least one number"
    out = []
    for p in parts:
        # Allow "I3=5.76" or "O4=0.208" -> use the number after the last "="
        if "=" in p:
            p = p.split("=")[-1].strip()
        try:
            out.append(float(p))
        except ValueError:
            return None, "Invalid number: " + p
    return out, None


# EEG row format: 14 values — time_stamp, FS, I1, I2, I3, I4, O1, O2, ACC_X, ACC_Y, ACC_Z, GYRO_X, GYRO_Y, GYRO_Z
EEG_ROW_LEN = 14
EEG_ROW_NAMES = ("time_stamp", "FS", "I1", "I2", "I3", "I4", "O1", "O2", "ACC_X", "ACC_Y", "ACC_Z", "GYRO_X", "GYRO_Y", "GYRO_Z")
EEG_CHANNEL_NAMES = ("I1", "I2", "I3", "I4", "O1", "O2")


def _eeg_is_full_row(nums):
    """True if nums is a full 14-value row (extra values ignored)."""
    return nums is not None and len(nums) >= EEG_ROW_LEN


def _eeg_missing_row_message(got_count):
    """Return error message listing which row variables are missing when got_count < 14."""
    if got_count >= EEG_ROW_LEN:
        return None
    missing = list(EEG_ROW_NAMES[got_count:])
    return "Missing: need 14 values (time_stamp, FS, I1, I2, I3, I4, O1, O2, ACC_X, ACC_Y, ACC_Z, GYRO_X, GYRO_Y, GYRO_Z). Got %d. Missing variables: %s" % (got_count, ", ".join(missing))


def _eeg_strip_mock_row(nums):
    """Extract EEG channel values from a full row or return nums unchanged. Full row = 14 values. Returns I1, I2, I3, I4, O1, O2 for metrics."""
    if nums is None:
        return nums
    if len(nums) >= EEG_ROW_LEN:
        return nums[2:8]  # I1, I2, I3, I4, O1, O2
    if len(nums) == 7:
        return nums[1:7]   # drop time_stamp (legacy)
    if len(nums) == 6:
        return nums[1:]    # legacy: time_stamp, FS, I3, I4, O3, O4 → drop time_stamp
    return nums


def _eeg_signal_and_fs(nums, default_fs=128):
    """If first value looks like sampling rate (1–2000) and rest like signal, return (signal, fs). Else (signal, default_fs)."""
    if not nums or len(nums) < 2:
        return nums, default_fs
    first = nums[0]
    if 1 <= first <= 2000 and len(nums) > 10:
        return nums[1:], int(round(first))
    return nums, default_fs


def _eeg_band_power(signal, fs, low_hz, high_hz):
    """Compute power in band (low_hz, high_hz) using FFT. signal in µV, returns power in µV² (scaled)."""
    if not _HAS_NUMPY or len(signal) < 8:
        return None
    n = len(signal)
    win = np.hanning(n)
    x = np.array(signal, dtype=float) * win
    n_fft = max(256, 2 ** int(np.ceil(np.log2(n))))
    X = np.fft.rfft(x, n=n_fft)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / fs)
    power = (np.abs(X) ** 2) / (n_fft ** 2)
    mask = (freqs >= low_hz) & (freqs <= high_hz)
    return float(np.sum(power[mask]))


def _compute(algo_id, value_str):
    """Compute result from document equations. value_str = single number or comma-separated."""
    nums, err = _parse_numbers(value_str)
    if err and (value_str or "").strip():
        num, parse_err = _parse_number(value_str)
        if parse_err:
            return None, parse_err
        nums = [num]

    # ----- Eye Tracking (Ch4 VOG) -----
    # Eq 1: Saccade latency T_lat = t_onset - t_stimulus
    if algo_id == "saccades-latency":
        if not nums or len(nums) < 2:
            return None, "Enter t_onset, t_stimulus (ms)"
        return nums[0] - nums[1], None
    # Eq 2: Peak velocity V_peak = sqrt(θ̇_h² + θ̇_v²)
    if algo_id == "saccades-peak-velocity":
        if len(nums) == 1:
            return nums[0], None
        if len(nums) < 2:
            return None, "Enter θ̇_h, θ̇_v (deg/s)"
        return math.sqrt(nums[0] ** 2 + nums[1] ** 2), None
    # Eq 3: Endpoint error (Dysmetria) ε = |θ_target - θ_eye|
    if algo_id == "saccades-amplitude":
        if not nums or len(nums) < 2:
            return None, "Enter θ_target, θ_eye (deg). Target <1–2°."
        return abs(nums[0] - nums[1]), None
    # Eq 4: BCEA = 2π σ_h σ_v √(1−ρ²) · χ²_P
    if algo_id == "fixation-area":
        if not nums or len(nums) < 4:
            return None, "Enter σ_h, σ_v, ρ, χ²_P (e.g. 0.5, 0.5, 0, 5.991)"
        sh, sv, rho, chi2 = nums[0], nums[1], nums[2], nums[3]
        if abs(rho) >= 1:
            return None, "|ρ| must be < 1"
        bcea = 2 * math.pi * sh * sv * math.sqrt(1 - rho ** 2) * chi2
        return round(bcea, 4), None
    # Eq 5: Pursuit gain Gsp = V_eye / V_target
    if algo_id == "smooth-pursuit-velocity-gain":
        if not nums or len(nums) < 2:
            return None, "Enter V_eye, V_target (deg/s)"
        if nums[1] == 0:
            return None, "V_target cannot be 0"
        return round(nums[0] / nums[1], 4), None
    # Eq 6: Retinal slip Eslip = |V_target - V_eye|
    if algo_id == "smooth-pursuit-mean-deviation":
        if not nums or len(nums) < 2:
            return None, "Enter V_target, V_eye (deg/s)"
        return abs(nums[0] - nums[1]), None
    # Eq 7: VOR Gain = Σ|V_eye| / Σ|V_head|
    if algo_id == "eye-v-r-ratio":
        if not nums or len(nums) < 2:
            return None, "Enter Σ|V_eye|, Σ|V_head|"
        if nums[1] == 0:
            return None, "Σ|V_head| cannot be 0"
        return round(nums[0] / nums[1], 4), None

    # ----- Kinematics / Balance -----
    # Eq 10: RMS_sway = sqrt((1/N)*Σ(x_i - x̄)²)
    if algo_id == "posture":
        if not nums or len(nums) < 2:
            return None, "Enter 2+ comma-separated samples (COP or trunk angle)"
        n = len(nums)
        mean_x = sum(nums) / n
        rms = math.sqrt(sum((x - mean_x) ** 2 for x in nums) / n)
        return round(rms, 4), None
    # Gait speed = distance / time
    if algo_id == "walking-speed":
        if not nums or len(nums) < 2:
            return None, "Enter distance (m), time (s)"
        if nums[1] == 0:
            return None, "Time cannot be 0"
        return round(nums[0] / nums[1], 4), None
    # Cadence = (steps * 60) / time_s
    if algo_id == "cadence":
        if not nums or len(nums) < 2:
            return None, "Enter number of steps, time (s)"
        if nums[1] == 0:
            return None, "Time cannot be 0"
        return round(nums[0] * 60 / nums[1], 2), None
    # Romberg ratio (Eq 11): Sway_EC / Sway_EO. Alert if > 2
    if algo_id == "balance-romberg":
        if not nums or len(nums) < 2:
            return None, "Enter Sway (eyes closed), Sway (eyes open)"
        if nums[1] == 0:
            return None, "Sway eyes open cannot be 0"
        return round(nums[0] / nums[1], 4), None
    # Gait symmetry (Eq 12): SI = |XL - XR| / (0.5*(XL+XR)) * 100%
    if algo_id == "gait-symmetry":
        if not nums or len(nums) < 2:
            return None, "Enter XL, XR (e.g. left/right step time). Target SI < 5%."
        xl, xr = nums[0], nums[1]
        if xl + xr == 0:
            return None, "XL + XR cannot be 0"
        si = 100 * abs(xl - xr) / (0.5 * (xl + xr))
        return round(si, 2), None

    # ----- Systems (from doc) -----
    # Average power load: sum of raw power / count or single value
    if algo_id == "average-power-load":
        if not nums:
            return None, "Enter value(s)"
        return round(sum(nums) / len(nums), 4), None
    # Orthogonal work: Orthogonal Power * N.frames → two values
    if algo_id == "orthogonal-work":
        if not nums or len(nums) < 2:
            return None, "Enter Orthogonal Power, N.frames"
        return round(nums[0] * nums[1], 4), None
    # Cumulative work: cum sum → sum of list
    if algo_id == "cumulative-work-done":
        if not nums:
            return None, "Enter value(s)"
        return round(sum(nums), 4), None
    # Online thermal budget: 20s mean → mean of values
    if algo_id == "online-thermal-budget":
        if not nums:
            return None, "Enter value(s)"
        return round(sum(nums) / len(nums), 4), None

    # ----- EEG: accept row (14 values: time_stamp, FS, I1..O2, ACC_*, GYRO_*); drop unwanted data; report Missing when needed -----
    # Row indices: 0=time_stamp, 1=FS, 2=I1, 3=I2, 4=I3, 5=I4, 6=O1, 7=O2, 8-14=ACC/GYRO

    if algo_id == "eeg-amplitude-rms":
        if _eeg_is_full_row(nums):
            channels = nums[2:8]  # I1..O2 only; drop time_stamp, FS, ACC, GYRO
            if len(channels) < 2:
                return None, "Missing: I1, I2 (need at least 2 channel values in row)"
            n = len(channels)
            rms = math.sqrt(sum(x * x for x in channels) / n)
            return round(rms, 4), None
        if nums and 8 <= len(nums) < EEG_ROW_LEN:
            return None, _eeg_missing_row_message(len(nums))
        nums = _eeg_strip_mock_row(nums)
        if not nums or len(nums) < 2:
            return None, "Missing: need 14 values (row) or 2+ channel values (I1..O2)"
        n = len(nums)
        rms = math.sqrt(sum(x * x for x in nums) / n)
        return round(rms, 4), None

    # Band power / PSD / centroid from 14-value row: use I1..O2 + FS only
    if _HAS_NUMPY and _eeg_is_full_row(nums) and algo_id in (
        "eeg-delta-power", "eeg-theta-power", "eeg-alpha-power", "eeg-beta-power", "eeg-gamma-power", "eeg-psd", "eeg-spectral-centroid"
    ):
        signal = list(nums[2:8])
        while len(signal) < 8:
            signal.append(0.0)
        fs_val = nums[1]
        if not (1 <= fs_val <= 2000):
            return None, "Missing: FS (sampling rate 1–2000 Hz) in row position 2"
        fs = int(round(fs_val))
        if algo_id == "eeg-delta-power":
            p = _eeg_band_power(signal, fs, 0.5, 4)
            return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
        if algo_id == "eeg-theta-power":
            p = _eeg_band_power(signal, fs, 4, 8)
            return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
        if algo_id == "eeg-alpha-power":
            p = _eeg_band_power(signal, fs, 8, 13)
            return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
        if algo_id == "eeg-beta-power":
            p = _eeg_band_power(signal, fs, 13, 30)
            return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
        if algo_id == "eeg-gamma-power":
            p = _eeg_band_power(signal, fs, 30, min(100, fs / 2 - 1))
            return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
        if algo_id == "eeg-psd":
            n, win = len(signal), np.hanning(len(signal))
            x = np.array(signal, dtype=float) * win
            n_fft = max(256, 2 ** int(np.ceil(np.log2(n))))
            power = (np.abs(np.fft.rfft(x, n=n_fft)) ** 2) / (n_fft ** 2)
            return round(float(np.sum(power)), 6), None
        if algo_id == "eeg-spectral-centroid":
            n, win = len(signal), np.hanning(len(signal))
            x = np.array(signal, dtype=float) * win
            n_fft = max(256, 2 ** int(np.ceil(np.log2(n))))
            freqs = np.fft.rfftfreq(n_fft, 1.0 / fs)
            power = np.abs(np.fft.rfft(x, n=n_fft)) ** 2
            if np.sum(power) == 0:
                return None, "Missing: I1..O2 (channel values) cannot all be zero for spectral centroid"
            return round(float(np.sum(freqs * power) / np.sum(power)), 2), None

    if _HAS_NUMPY and nums and 9 <= len(nums) < EEG_ROW_LEN and algo_id in (
        "eeg-delta-power", "eeg-theta-power", "eeg-alpha-power", "eeg-beta-power", "eeg-gamma-power", "eeg-psd", "eeg-spectral-centroid"
    ):
        return None, _eeg_missing_row_message(len(nums))

    if _HAS_NUMPY and nums and len(nums) >= 8:
        signal, fs = _eeg_signal_and_fs(nums)
        if len(signal) >= 8:
            if algo_id == "eeg-delta-power":
                p = _eeg_band_power(signal, fs, 0.5, 4)
                return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
            if algo_id == "eeg-theta-power":
                p = _eeg_band_power(signal, fs, 4, 8)
                return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
            if algo_id == "eeg-alpha-power":
                p = _eeg_band_power(signal, fs, 8, 13)
                return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
            if algo_id == "eeg-beta-power":
                p = _eeg_band_power(signal, fs, 13, 30)
                return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
            if algo_id == "eeg-gamma-power":
                p = _eeg_band_power(signal, fs, 30, min(100, fs / 2 - 1))
                return (round(p, 6), None) if p is not None else (None, "Need 8+ samples")
            if algo_id == "eeg-psd":
                # Total power (sum over all bins)
                n = len(signal)
                win = np.hanning(n)
                x = np.array(signal, dtype=float) * win
                n_fft = max(256, 2 ** int(np.ceil(np.log2(n))))
                X = np.fft.rfft(x, n=n_fft)
                power = (np.abs(X) ** 2) / (n_fft ** 2)
                total = float(np.sum(power))
                return round(total, 6), None
            if algo_id == "eeg-spectral-centroid":
                n = len(signal)
                win = np.hanning(n)
                x = np.array(signal, dtype=float) * win
                n_fft = max(256, 2 ** int(np.ceil(np.log2(n))))
                X = np.fft.rfft(x, n=n_fft)
                freqs = np.fft.rfftfreq(n_fft, 1.0 / fs)
                power = np.abs(X) ** 2
                if np.sum(power) == 0:
                    return None, "Zero power"
                centroid = float(np.sum(freqs * power) / np.sum(power))
                return round(centroid, 2), None

    if algo_id == "eeg-relative-power":
        if _eeg_is_full_row(nums):
            channels = nums[2:8]
            total = sum(channels)
            if total == 0:
                return None, "Missing: I1..O2 (channel values) cannot all be zero for relative power"
            return round(100 * channels[2] / total, 2), None
        if nums and len(nums) not in (2, EEG_ROW_LEN):
            return None, _eeg_missing_row_message(len(nums)) or "Missing: need 2 values (Band, Total) or 14-value row"
        if not nums or len(nums) < 2:
            return None, "Missing: need 2 values (Band_power, Total_power) or 14-value row"
        total = sum(nums)
        if total == 0:
            return None, "Missing: Total_power cannot be 0"
        if len(nums) == 2:
            return round(100 * nums[0] / nums[1], 2), None
        return round(100 * nums[0] / total, 2), None

    if algo_id == "eeg-engagement-index":
        if _eeg_is_full_row(nums):
            p_beta, p_alpha, p_theta = nums[5], nums[4], nums[3]
            denom = p_alpha + p_theta
            if denom == 0:
                return None, "Missing: I3 (P_alpha) + I2 (P_theta) cannot be zero"
            return round(p_beta / denom, 4), None
        if nums and len(nums) not in (3, EEG_ROW_LEN):
            return None, _eeg_missing_row_message(len(nums)) or "Missing: need 3 values (P_beta, P_alpha, P_theta) or 14-value row"
        if not nums or len(nums) < 3:
            return None, "Missing: need 3 values (P_beta, P_alpha, P_theta) or 14-value row"
        p_beta, p_alpha, p_theta = nums[0], nums[1], nums[2]
        denom = p_alpha + p_theta
        if denom == 0:
            return None, "Missing: P_alpha + P_theta cannot be 0"
        return round(p_beta / denom, 4), None

    if algo_id == "eeg-faa":
        if _eeg_is_full_row(nums):
            p_f4, p_f3 = nums[5], nums[4]
            if p_f4 <= 0 or p_f3 <= 0:
                return None, "Missing: I4 and I3 must be > 0 for FAA (alpha power)"
            return round(math.log(p_f4) - math.log(p_f3), 4), None
        if nums and len(nums) not in (2, EEG_ROW_LEN):
            return None, _eeg_missing_row_message(len(nums)) or "Missing: need 2 values (P_alpha_F4, P_alpha_F3) or 14-value row"
        if not nums or len(nums) < 2:
            return None, "Missing: need 2 values (P_alpha_F4, P_alpha_F3) or 14-value row"
        if nums[0] <= 0 or nums[1] <= 0:
            return None, "Missing: P_alpha_F4 and P_alpha_F3 must be > 0"
        return round(math.log(nums[0]) - math.log(nums[1]), 4), None

    if algo_id == "eeg-p300-latency":
        if _eeg_is_full_row(nums):
            return None, "This metric does not use the 14-value row. Missing: enter latency (ms) only, e.g. 300"
        if not nums:
            return None, "Missing: enter latency (ms)"
        return round(nums[0], 2), None

    if algo_id == "eeg-n200-amplitude":
        if _eeg_is_full_row(nums):
            return None, "This metric does not use the 14-value row. Missing: enter amplitude (µV) only, e.g. -2.5"
        if not nums:
            return None, "Missing: enter amplitude (µV)"
        return round(nums[0], 4), None

    if algo_id == "eeg-contact-quality":
        if _eeg_is_full_row(nums):
            return None, "This metric does not use the 14-value row. Missing: enter CQ value(s) 0–4 per channel"
        if not nums:
            return None, "Missing: enter CQ value(s)"
        return round(sum(nums) / len(nums), 2), None

    # EEG band power / PSD / centroid without numpy or too few samples
    if algo_id in ("eeg-delta-power", "eeg-theta-power", "eeg-alpha-power", "eeg-beta-power", "eeg-gamma-power", "eeg-psd", "eeg-spectral-centroid"):
        if not _HAS_NUMPY:
            return None, "Install numpy for band power (pip install numpy)"
        if not nums or len(nums) < 8:
            return None, "Enter 8+ samples (µV). Optional: fs as first value, e.g. 128, then channel samples."
        # Already handled above if we had enough samples
        return None, "Enter 8+ comma-separated samples (µV); optional first value = fs (Hz)."

    # Single number fallback
    if nums and len(nums) == 1:
        return nums[0], None
    if nums and len(nums) > 1:
        return round(sum(nums) / len(nums), 4), None
    num, parse_err = _parse_number(value_str)
    if parse_err:
        return None, parse_err
    return num, None


def _format_output(output):
    if isinstance(output, float) and output == int(output):
        return int(output)
    return output


# Example: one row = 14 values (time_stamp, FS, I1, I2, I3, I4, O1, O2, ACC_X, ACC_Y, ACC_Z, GYRO_X, GYRO_Y, GYRO_Z)
EXAMPLE_MOCK_ROW = {
    "time_stamp": 0.0,
    "FS": 128.0,
    "I1": 0.5,
    "I2": 0.8,
    "I3": 5.76189915,
    "I4": 1.2007786,
    "O1": 0.2081730,
    "O2": 0.2081730,
    "ACC_X": 0.0,
    "ACC_Y": 0.0,
    "ACC_Z": 9.8,
    "GYRO_X": 0.0,
    "GYRO_Y": 0.0,
    "GYRO_Z": 0.0,
}


def _eeg_example_from_mock_row():
    """Compute example metrics from EXAMPLE_MOCK_ROW for display in the app."""
    I1 = EXAMPLE_MOCK_ROW["I1"]
    I2 = EXAMPLE_MOCK_ROW["I2"]
    I3 = EXAMPLE_MOCK_ROW["I3"]
    I4 = EXAMPLE_MOCK_ROW["I4"]
    O1 = EXAMPLE_MOCK_ROW["O1"]
    O2 = EXAMPLE_MOCK_ROW["O2"]
    channels = [I1, I2, I3, I4, O1, O2]
    n = len(channels)

    # Amplitude RMS over 6 EEG channels
    rms = math.sqrt(sum(x * x for x in channels) / n) if n else 0

    total_power = I1 + I2 + I3 + I4 + O1 + O2
    total_power = total_power if total_power > 0 else 1

    rel_I3 = round(100 * I3 / total_power, 2)
    rel_I4 = round(100 * I4 / total_power, 2)
    rel_O1 = round(100 * O1 / total_power, 2)
    rel_O2 = round(100 * O2 / total_power, 2)

    # I_eng: P_beta / (P_alpha + P_theta). Example: I4=beta, I3=alpha, I2=theta
    p_alpha, p_theta, p_beta = I3, I2, I4
    denom = p_alpha + p_theta
    i_eng = round(p_beta / denom, 4) if denom else 0

    # FAA: I4=F4, I3=F3
    faa = round(math.log(I4) - math.log(I3), 4) if I4 > 0 and I3 > 0 else None

    row_str = ", ".join(f"{k}={v}" for k, v in EXAMPLE_MOCK_ROW.items())
    input_row = ", ".join(str(v) for v in [EXAMPLE_MOCK_ROW["time_stamp"], EXAMPLE_MOCK_ROW["FS"], I1, I2, I3, I4, O1, O2, EXAMPLE_MOCK_ROW["ACC_X"], EXAMPLE_MOCK_ROW["ACC_Y"], EXAMPLE_MOCK_ROW["ACC_Z"], EXAMPLE_MOCK_ROW["GYRO_X"], EXAMPLE_MOCK_ROW["GYRO_Y"], EXAMPLE_MOCK_ROW["GYRO_Z"]])

    return {
        "row": EXAMPLE_MOCK_ROW,
        "row_str": row_str,
        "rms": round(rms, 4),
        "total_power": round(total_power, 4),
        "relative_power_I3": rel_I3,
        "relative_power_I4": rel_I4,
        "relative_power_O1": rel_O1,
        "relative_power_O2": rel_O2,
        "i_eng": i_eng,
        "faa": faa,
        "input_rms": ", ".join(str(x) for x in channels),
        "input_row": input_row,
        "input_relative": f"{I3}, {total_power}",
        "input_i_eng": f"{p_beta}, {p_alpha}, {p_theta}",
        "input_faa": f"{I4}, {I3}",
    }


@app.route("/")
def index():
    eeg_example = _eeg_example_from_mock_row()
    return render_template(
        "index.html",
        streams=STREAMS,
        stream_algorithms=STREAM_ALGORITHMS,
        eeg_example=eeg_example,
    )


@app.route("/api/calculate/<algo_id>", methods=["POST"])
def calculate(algo_id):
    data = request.get_json() or {}
    value = data.get("value")

    result = _compute(algo_id, value)
    if isinstance(result, tuple):
        out, err = result
        output = err if err else _format_output(out)
    else:
        output = _format_output(result)

    return jsonify({"output": output, "algo_id": algo_id})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
