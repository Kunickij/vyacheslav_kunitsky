import http from 'k6/http';
import { check } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8002';

export const options = {
  scenarios: {
    mixed_load: {
      executor: 'constant-arrival-rate',
      rate: Number(__ENV.RATE || 1),
      timeUnit: '1s',
      duration: __ENV.DURATION || '30s',
      preAllocatedVUs: 2,
      maxVUs: 5,
      gracefulStop: '180s',
    },
  },
  thresholds: {
    'http_req_duration{phase:load}': ['p(95)<500'],
    'http_req_failed{phase:load}': ['rate<0.01'],
  },
};

function login(email, password) {
  const response = http.post(
    `${BASE_URL}/auth/login`,
    { username: email, password: password },
    {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      tags: { phase: 'setup', name: 'SETUP login' },
    }
  );

  if (response.status !== 200) {
    throw new Error(`Login failed: HTTP ${response.status}`);
  }

  return response.json('access_token');
}

export function setup() {
  const userToken = login(__ENV.USER_EMAIL, __ENV.USER_PASSWORD);
  const adminToken = login(__ENV.ADMIN_EMAIL, __ENV.ADMIN_PASSWORD);

  const headers = { Authorization: `Bearer ${userToken}` };

  const ticketsResponse = http.get(
    `${BASE_URL}/tickets/?page_size=20`,
    {
      headers,
      tags: { phase: 'setup', name: 'SETUP tickets' },
    }
  );

  const categoriesResponse = http.get(`${BASE_URL}/categories/`, {
    tags: { phase: 'setup', name: 'SETUP categories' },
  });

  if (ticketsResponse.status !== 200 || categoriesResponse.status !== 200) {
    throw new Error('Не удалось получить тестовые заявки или категории');
  }

  const tickets = ticketsResponse.json();
  const categories = categoriesResponse.json();

  if (!tickets.length || !categories.length) {
    throw new Error('Для теста нужны хотя бы одна заявка и одна категория');
  }

  return {
    userToken,
    adminToken,
    ticketIds: tickets.map(ticket => ticket.id),
    categoryIds: categories.map(category => category.id),
  };
}

const operations = [
  { weight: 24, name: 'list' },
  { weight: 15, name: 'detail' },
  { weight: 10, name: 'comments_get' },
  { weight: 8, name: 'response_time' },
  { weight: 10, name: 'ticket_create' },
  { weight: 8, name: 'comment_create' },
  { weight: 5, name: 'status_update' },
  { weight: 7, name: 'categories_get' },
  { weight: 2, name: 'category_create' },
  { weight: 2, name: 'register' },
  { weight: 7, name: 'me' },
  { weight: 2, name: 'summary' },
];

function chooseOperation() {
  let value = Math.random() * 100;

  for (const operation of operations) {
    value -= operation.weight;
    if (value < 0) return operation.name;
  }

  return 'list';
}

function auth(token) {
  return { headers: { Authorization: `Bearer ${token}` } };
}

function send(name, method, url, body, params) {
  const response = http.request(method, url, body, {
    ...(params || {}),
    tags: {
      ...((params && params.tags) || {}),
      phase: 'load',
      name,
    },
  });

  check(response, {
    [`${name}: expected successful response`]: r =>
      r.status >= 200 && r.status < 300,
  });

  return response;
}

export default function (data) {
  const ticketId = data.ticketIds[
    (__VU + __ITER) % data.ticketIds.length
  ];

  const categoryId = data.categoryIds[
    (__VU + __ITER) % data.categoryIds.length
  ];

  const userAuth = auth(data.userToken);
  const adminAuth = auth(data.adminToken);
  const operation = chooseOperation();

  switch (operation) {
    case 'list':
      send('GET /tickets/', 'GET',
        `${BASE_URL}/tickets/?page_size=20`, null, userAuth);
      break;

    case 'detail':
      send('GET /tickets/{ticket_id}', 'GET',
        `${BASE_URL}/tickets/${ticketId}`, null, userAuth);
      break;

    case 'comments_get':
      send('GET /tickets/{ticket_id}/comments', 'GET',
        `${BASE_URL}/tickets/${ticketId}/comments`, null, userAuth);
      break;

    case 'response_time':
      send('GET /tickets/{ticket_id}/response-time', 'GET',
        `${BASE_URL}/tickets/${ticketId}/response-time`, null, userAuth);
      break;

    case 'ticket_create':
      send('POST /tickets/', 'POST', `${BASE_URL}/tickets/`,
        JSON.stringify({
          category_id: categoryId,
          title: `Load test ${__VU}-${__ITER}`,
          description: 'Ticket created during the mixed load test.',
        }),
        {
          ...userAuth,
          headers: {
            ...userAuth.headers,
            'Content-Type': 'application/json',
          },
        });
      break;

    case 'comment_create':
      send('POST /tickets/{ticket_id}/comments', 'POST',
        `${BASE_URL}/tickets/${ticketId}/comments`,
        JSON.stringify({ content: `Load test comment ${__VU}-${__ITER}` }),
        {
          ...userAuth,
          headers: {
            ...userAuth.headers,
            'Content-Type': 'application/json',
          },
        });
      break;

    case 'status_update':
      send('PATCH /tickets/{ticket_id}/status', 'PATCH',
        `${BASE_URL}/tickets/${ticketId}/status`,
        JSON.stringify({ status: 'in_progress' }),
        {
          ...adminAuth,
          headers: {
            ...adminAuth.headers,
            'Content-Type': 'application/json',
          },
        });
      break;

    case 'categories_get':
      send('GET /categories/', 'GET',
        `${BASE_URL}/categories/`);
      break;

    case 'category_create': {
      const categoryName = `load-${__VU}-${__ITER}-${Date.now()}`;
      const url = `${BASE_URL}/categories/?name=${encodeURIComponent(categoryName)}&response_time_limit=60`;
      send('POST /categories/', 'POST', url, null, adminAuth);
      break;
    }

    case 'register':
      send('POST /auth/register', 'POST',
        `${BASE_URL}/auth/register`,
        JSON.stringify({
          email: `load-${__VU}-${__ITER}-${Date.now()}@example.com`,
          full_name: 'Load Test User',
          password: 'LoadTestPassword123!',
        }),
        {
          headers: { 'Content-Type': 'application/json' },
        });
      break;

    case 'me':
      send('GET /auth/me', 'GET',
        `${BASE_URL}/auth/me`, null, userAuth);
      break;

    case 'summary':
      send('GET /tickets/summary/categories', 'GET',
        `${BASE_URL}/tickets/summary/categories`, null, adminAuth);
      break;
  }
}
