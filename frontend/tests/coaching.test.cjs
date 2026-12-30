const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../js/main.js'), 'utf8');
const setup = source.lastIndexOf('  $(function () {');

function makeCoach() {
  let alerts = 0;
  const saved = new Map([['upright-ai-baseline', '{"front":[54,1,2]}']]);
  const localStorage = {
    getItem: (key) => saved.get(key) || null,
    setItem: (key, value) => saved.set(key, value)
  };
  const context = vm.createContext({
    localStorage,
    window: { localStorage, jQuery: () => ({ text() {}, prop() {} }) },
    beep() { alerts++; }
  });
  vm.runInContext(source.slice(0, setup) + `
    playAlert = beep;
    Object.assign(globalThis, {
      buildBaselineProfile, evaluateBaselineDeviation, updateCoaching, updateCalibration, pauseCoaching,
      startCalibration() { calibration = { samples: [] }; },
      reconnect(socket) { analysisSocket = socket; sendBaselines(); },
      status() { return coachStatus; }
    });
  })();
  `, context);
  return { coach: context, saved, alerts: () => alerts };
}

const stable = { view_mode: 'front', total_score: 79, neck_angle: 54, shoulder_tilt: 1, body_tilt: 2, correction_target: null };

function runFrames(coach, data, start, end) {
  for (let now = start; now <= end; now += 250) coach.updateCoaching({ ...data }, now);
}

test('adaptive margins retain the default for old baselines and ignore small noise', () => {
  const { coach } = makeCoach();
  const samples = [53, 55, 53, 55, 53, 55].map((neck) => [neck, 1, 2]);
  const profile = coach.buildBaselineProfile(samples);
  const posture = { ...stable, neck_angle: 45 };
  assert.equal(profile.angles[0], 54);
  assert.equal(profile.margins[0], 10);
  assert.equal(coach.evaluateBaselineDeviation(posture, [54, 1, 2], null).target, 'neck');
  assert.equal(coach.evaluateBaselineDeviation(posture, profile, null), null);
  assert.equal(coach.evaluateBaselineDeviation({ ...posture, neck_angle: 43 }, profile, null).target, 'neck');
  assert.equal(coach.buildBaselineProfile(samples.concat([[68, 1, 2]])), null);
});

test('side view can save neck and trunk with no calibrated shoulder', () => {
  const { coach, saved } = makeCoach();
  coach.startCalibration();
  for (let now = 0; now <= 5000; now += 500) {
    coach.updateCalibration({ ...stable, view_mode: 'side', forward_ratio: 0.18, shoulder_measurement_ok: false }, now);
  }
  const side = JSON.parse(saved.get('upright-ai-baseline')).side;
  assert.deepEqual(side.reference, { angle: 54, ratio: 0.18 });
  assert.deepEqual(side.angles, [54, null, 2]);
  assert.equal(coach.evaluateBaselineDeviation({ ...stable, shoulder_tilt: 14 }, side, null), null);
  assert.equal(coach.evaluateBaselineDeviation({ ...stable, body_tilt: 8 }, side, null).target, 'body');
});

test('personal warning holds per target, recovers, and respects audio cooldown', () => {
  const { coach, alerts } = makeCoach();
  const neck = { ...stable, neck_angle: 45 };
  const shoulder = { ...stable, shoulder_tilt: 6 };
  runFrames(coach, neck, 0, 1500);
  runFrames(coach, shoulder, 1750, 4500);
  assert.equal(coach.status(), 'Good');
  runFrames(coach, shoulder, 4750, 4750);
  assert.equal(coach.status(), 'Warning');
  assert.equal(alerts(), 1);
  runFrames(coach, stable, 5000, 7000);
  assert.equal(coach.status(), 'Good');
  runFrames(coach, neck, 7250, 10250);
  assert.equal(coach.status(), 'Warning');
  assert.equal(alerts(), 1);
  runFrames(coach, { ...neck, view_mode: 'side' }, 10500, 11000);
  assert.equal(coach.status(), 'Good');
});

test('gaps and hidden shoulders do not build a warning; absolute critical still works', () => {
  const { coach, alerts } = makeCoach();
  runFrames(coach, { ...stable, shoulder_tilt: 8, shoulder_measurement_ok: false }, 0, 3250);
  assert.equal(coach.status(), 'Good');
  const critical = { ...stable, total_score: 55, neck_angle: 38 };
  runFrames(coach, critical, 3500, 5500);
  runFrames(coach, critical, 7000, 9750);
  assert.equal(coach.status(), 'Good');
  runFrames(coach, critical, 10000, 10000);
  assert.equal(coach.status(), 'Critical');
  assert.equal(alerts(), 1);
});

test('front-view lateral motion cannot trigger a personal neck warning at grade zero', () => {
  const { coach, alerts } = makeCoach();
  runFrames(coach, { ...stable, fhp_grade: 0, neck_angle: 30 }, 0, 4000);
  assert.equal(coach.status(), 'Good');
  assert.equal(alerts(), 0);
});

test('missing measurements stay null while a measured zero remains valid', () => {
  const api = vm.createContext({ window: { location: {} } });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../js/api.js'), 'utf8'), api);
  const valid = { visibility_ok: true, measurement_ok: true, total_score: 0,
    neck_angle_deg: 55, upper_body_tilt_deg: 0, shoulder_measurement_ok: false };
  const measured = api.mapBackendPayload(valid);
  assert.equal(measured.measurement_ok, true);
  assert.equal(measured.total_score, 0);
  assert.equal(measured.shoulder_tilt, null);
  for (const override of [{ measurement_ok: false }, { total_score: null }, { has_pose: false },
    { forward_head_measurement_ok: false }]) {
    const result = api.mapBackendPayload({ ...valid, ...override });
    assert.equal(result.status, 'Unavailable');
    assert.equal(result.measurement_ok, false);
    assert.equal(result.total_score, null);
    assert.equal(result.neck_angle, null);
  }
});

test('front calibration stores median depth and resends it on a new connection', () => {
  const { coach, saved } = makeCoach();
  coach.startCalibration();
  for (let now = 0; now <= 5000; now += 500) {
    coach.updateCalibration({ ...stable, head_forward_z: now === 3000 ? -0.31 : -0.3 }, now);
  }
  assert.equal(JSON.parse(saved.get('upright-ai-baseline')).front.reference.z, -0.3);
  const messages = [];
  coach.WebSocket = { OPEN: 1 };
  coach.reconnect({ readyState: 1, send: (text) => messages.push(JSON.parse(text)) });
  assert.deepEqual(messages, [{ type: 'baseline', profiles: { front: { z: -0.3 } } }]);
});

test('unstable depth and tracking gaps preserve the previous baseline', () => {
  const { coach, saved } = makeCoach();
  const previous = saved.get('upright-ai-baseline');
  coach.startCalibration();
  for (let now = 0; now <= 5000; now += 500) {
    coach.updateCalibration({ ...stable, head_forward_z: now === 3000 ? -0.45 : -0.3 }, now);
  }
  assert.equal(saved.get('upright-ai-baseline'), previous);
  for (const now of [6000, 6500, 7000, 7500, 8000, 8500, 9000, 9500, 11000]) {
    coach.updateCalibration({ ...stable, head_forward_z: -0.3 }, now);
  }
  assert.equal(saved.get('upright-ai-baseline'), previous);
});

test('partial side view supports angle-only calibration without inventing trunk values', () => {
  const { coach, saved } = makeCoach();
  const api = vm.createContext({ window: { location: {} } });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../js/api.js'), 'utf8'), api);
  const data = api.mapBackendPayload({ measurement_mode: 'upper_body', visibility_ok: true,
    measurement_ok: true, total_score: 90, neck_angle_deg: 60, view_mode: 'side',
    upper_body_tilt_deg: null, forward_ratio: null, shoulder_measurement_ok: false });
  assert.equal(data.measurement_ok, true);
  assert.equal(data.body_tilt, null);
  coach.startCalibration();
  for (let now = 0; now <= 5000; now += 500) coach.updateCalibration(data, now);
  const profile = JSON.parse(saved.get('upright-ai-baseline')).side;
  assert.deepEqual(profile.reference, { angle: 60, ratio: null });
  assert.deepEqual(profile.angles, [60, null, null]);
  assert.equal(coach.evaluateBaselineDeviation({ ...data, body_tilt: 20 }, profile, null), null);
});

test('head rotation preserves direction and pauses scoring', () => {
  const api = vm.createContext({ window: { location: {} } });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../js/api.js'), 'utf8'), api);
  const data = api.mapBackendPayload({ measurement_ok: false, head_direction: 'right',
    measurement_reason: 'head_right', head_yaw_deg: -41, head_pitch_deg: 0 });
  assert.equal(data.measurement_ok, false);
  assert.equal(data.head_direction, 'right');
  assert.equal(data.head_yaw_deg, -41);
  assert.equal(data.head_pitch_deg, 0);
  assert.equal(data.total_score, null);
});

test('oblique calibration sends depth and angle without overwriting front', () => {
  const { coach, saved } = makeCoach();
  coach.startCalibration();
  for (let t = 0; t <= 5000; t += 500) {
    coach.updateCalibration({ ...stable, view_mode: 'oblique', head_forward_z: -0.17 }, t);
  }
  const profiles = JSON.parse(saved.get('upright-ai-baseline'));
  assert.deepEqual(profiles.front, [54, 1, 2]);
  assert.deepEqual(profiles.oblique.reference, { z: -0.17, angle: 54 });
  coach.WebSocket = { OPEN: 1 };
  const messages = [];
  coach.reconnect({ readyState: 1, send: text => messages.push(JSON.parse(text)) });
  assert.deepEqual(messages[0].profiles.oblique, profiles.oblique.reference);
});
