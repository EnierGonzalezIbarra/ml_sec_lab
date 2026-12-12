import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';

export const options = {
  vus: 10,
  duration: '60s',
  thresholds: {
    http_req_duration: ['p(95)<800'],
    http_req_failed: ['rate<0.10'],
  },
};

const errors = new Counter('https_errors');
const duration = new Trend('https_req_duration');

export default function () {
  const res = http.get(__ENV.WEB_URL || 'https://web.lab/', {
    headers: { 'Accept': 'text/html' },
  });
  const ok = check(res, {
    'status 2xx': (r) => r.status >= 200 && r.status < 300,
  });
  if (!ok) errors.add(1);
  duration.add(res.timings.duration);
  sleep(1);
}

export function handleSummary(data) {
  return {
    stdout: JSON.stringify({
      rps: data.metrics.http_reqs && data.metrics.http_reqs.rate || 0,
      p95_ms: (data.metrics.http_req_duration && data.metrics.http_req_duration.values && data.metrics.http_req_duration.values['p(95)']) || 0,
      error_rate: (data.metrics.errors && data.metrics.errors.values && data.metrics.errors.values.rate) || 0,
      checks: data.metrics.checks && data.metrics.checks.values && data.metrics.checks.values.rate || 0,
    }),
  };
}
