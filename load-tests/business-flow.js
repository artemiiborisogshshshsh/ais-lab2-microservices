import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Counter } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://api-gateway:8000";

const MODE = __ENV.MODE || "smoke";

const SMOKE = MODE === "smoke";
const STABLE = MODE === "stable";

const businessSuccess = new Rate("business_success");
const ordersCreated = new Counter("orders_created");

const expected200 = http.expectedStatuses(200);
const expected201 = http.expectedStatuses(201);

export const options = {
  ...(SMOKE
    ? {
        vus: 1,
        iterations: 3,
      }
    : STABLE
      ? {
          vus: 20,
          duration: "120s",
        }
      : {
          stages: [
            { duration: "20s", target: 20 },
            { duration: "20s", target: 50 },
            { duration: "20s", target: 100 },
            { duration: "60s", target: 100 },
            { duration: "20s", target: 0 },
          ],
        }),

  setupTimeout: "60s",

  summaryTrendStats: ["avg", "min", "med", "p(50)", "p(95)", "p(99)", "max"],

  summaryTimeUnit: "ms",

  thresholds: {
    "http_req_failed{phase:load}": [SMOKE ? "rate==0" : "rate<0.01"],

    "http_req_duration{phase:load}": ["p(95)<2000"],

    "http_reqs{phase:load}": ["count>0"],

    business_success: [SMOKE ? "rate==1" : "rate>0.99"],

    orders_created: [SMOKE ? "count==3" : "count>0"],
  },
};

function parseJson(response) {
  try {
    return response.json();
  } catch (_) {
    return null;
  }
}

function requestParams(phase, operation, token = null, expected = expected200) {
  const headers = {
    "Content-Type": "application/json",
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  return {
    headers,
    timeout: "15s",
    redirects: 0,
    responseCallback: expected,
    tags: {
      phase,
      operation,
      name: operation,
    },
  };
}

export function setup() {
  const suffix = `${Date.now()}_${Math.floor(Math.random() * 100000)}`;

  const username = `k6_${suffix}`;
  const email = `${username}@example.com`;
  const password = "Lab9LoadTest123!";

  const registration = http.post(
    `${BASE_URL}/auth/register`,
    JSON.stringify({
      username,
      email,
      password,
      phone: "+79990000001",
    }),
    requestParams("setup", "register", null, expected201),
  );

  if (registration.status !== 201) {
    throw new Error(`Registration failed: HTTP ${registration.status}`);
  }

  const login = http.post(
    `${BASE_URL}/auth/login`,
    JSON.stringify({ email, password }),
    requestParams("setup", "login"),
  );

  const loginData = parseJson(login);

  if (login.status !== 200 || !loginData || !loginData.access_token) {
    throw new Error(`Setup login failed: HTTP ${login.status}`);
  }

  const me = http.get(
    `${BASE_URL}/auth/me`,
    requestParams("setup", "current_user", loginData.access_token),
  );

  const user = parseJson(me);

  if (me.status !== 200 || !user || !user.user_id) {
    throw new Error(`Failed to get user ID: HTTP ${me.status}`);
  }

  console.log("Test user registered successfully");
  console.log(`Test mode: ${MODE}`);

  return {
    email,
    password,
    userId: user.user_id,
  };
}

export default function (data) {
  let success = false;

  try {
    // 1. Login

    const login = http.post(
      `${BASE_URL}/auth/login`,
      JSON.stringify({
        email: data.email,
        password: data.password,
      }),
      requestParams("load", "login"),
    );

    const loginData = parseJson(login);

    const loginOk = check(login, {
      "login: HTTP 200": (r) => r.status === 200,

      "login: JWT received": () => Boolean(loginData && loginData.access_token),
    });

    if (!loginOk) {
      return;
    }

    const token = loginData.access_token;

    // 2. Catalog

    const catalog = http.get(
      `${BASE_URL}/catalog/products`,
      requestParams("load", "catalog", token),
    );

    const catalogData = parseJson(catalog);

    const catalogOk = check(catalog, {
      "catalog: HTTP 200": (r) => r.status === 200,

      "catalog: products received": () =>
        Boolean(
          catalogData &&
          Array.isArray(catalogData.products) &&
          catalogData.products.length > 0,
        ),
    });

    if (!catalogOk) {
      return;
    }

    const product =
      catalogData.products[
        Math.floor(Math.random() * catalogData.products.length)
      ];

    // 3. Create order

    const order = http.post(
      `${BASE_URL}/orders`,
      JSON.stringify({
        userId: data.userId,

        items: [
          {
            productId: product.id,
            quantity: 1,
          },
        ],

        totalAmount: product.price,
        simulateFailure: false,
      }),
      requestParams("load", "create_order", token, expected201),
    );

    const orderData = parseJson(order);

    const orderOk = check(order, {
      "order: HTTP 201": (r) => r.status === 201,

      "order: ID received": () => Boolean(orderData && orderData.id),
    });

    if (!orderOk) {
      return;
    }

    ordersCreated.add(1);
    success = true;
  } finally {
    businessSuccess.add(success);
    sleep(1);
  }
}
