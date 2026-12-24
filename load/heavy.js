import http from 'k6/http';
import { check } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8002';

export const options = {
  scenarios: {
    heavy_load: {
      executor: 'constant-arrival-rate',
      rate: Number(__ENV.RATE || 1),
      timeUnit: '1s',
      duration: __ENV.DURATION || '30s',
      preAllocatedVUs: 1,
      maxVUs: 2,
      gracefulStop: '90s',
    },
  },
  thresholds: {
    'http_req_duration{phase:load}': ['p(95)<500'],
    'http_req_failed{phase:load}': ['rate<0.01'],
  },
};

export function setup() {
  const response = http.post(
    `${BASE_URL}/auth/login`,
    {
      username: __ENV.ADMIN_EMAIL,
      password: __ENV.ADMIN_PASSWORD,
    },
    {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      tags: { phase: 'setup', name: 'SETUP login' },
    }
  );

  if (response.status !== 200) {
    throw new Error(`Login failed: HTTP ${response.status}`);
  }

  return { token: response.json('access_token') };
}

export default function (data) {
  const response = http.get(
    `${BASE_URL}/tickets/summary/categories`,
    {
      headers: { Authorization: `Bearer ${data.token}` },
      tags: {
        phase: 'load',
        name: 'GET /tickets/summary/categories',
      },
      timeout: '60s',
    }
  );

  check(response, {
    'summary: expected successful response': r =>
      r.status >= 200 && r.status < 300,
  });
}
