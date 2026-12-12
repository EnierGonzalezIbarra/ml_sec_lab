import http from 'k6/http';
import { check, sleep, group } from 'k6';
import { Counter, Trend } from 'k6/metrics';

export const options = {
  vus: 5,
  duration: '300s',
  thresholds: {
    http_req_duration: ['p(95)<1000'],
  },
};

const errors = new Counter('mix_errors');
const duration = new Trend('mix_req_duration');

const SERVICES = [
  { name: 'web_http',   url: __ENV.WEB_URL   || 'http://web.lab/' },
  { name: 'web_https',  url: __ENV.WEB_HTTPS || 'https://web.lab/' },
  { name: 'dns',        url: __ENV.DNS_URL   || 'http://dns.lab/' },
];

export default function () {
  for (const svc of SERVICES) {
    group(svc.name, function () {
      const res = http.get(svc.url);
      const ok = check(res, { 'status 2xx': (r) => r.status >= 200 && r.status < 300 });
      if (!ok) errors.add(1);
      duration.add(res.timings.duration);
    });
    sleep(2);
  }
}

export function handleSummary(data) {
  return {
    stdout: JSON.stringify({
      rps: data.metrics.http_reqs && data.metrics.http_reqs.rate || 0,
      p95_ms: (data.metrics.http_req_duration && data.metrics.http_req_duration.values && data.metrics.http_req_duration.values['p(95)']) || 0,
      error_rate: (data.metrics.errors && data.metrics.errors.values && data.metrics.errors.values.rate) || 0,
    }),
  };
}
