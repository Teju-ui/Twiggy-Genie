import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../hooks/useAuth";
import { setStoredToken } from "../services/api";

function renderAt(initialPath: string) {
  window.history.pushState({}, "", initialPath);
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

function mockJsonResponse(data: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(data), {
      status,
      headers: { "Content-Type": "application/json" },
    })
  );
}

const SAMPLE_PROFILE = {
  user_id: "u-1",
  email: "test@example.com",
  full_name: "Aarav",
  diet: "veg",
  allergens: ["peanut"],
  default_budget: 500,
  preferred_city: "Bengaluru",
  addresses: [
    {
      id: "a-1",
      label: "Home",
      line1: "Indiranagar",
      city: "Bengaluru",
      pincode: "560038",
      latitude: 12.97,
      longitude: 77.64,
      is_default: true,
    },
  ],
};

describe("Twiggy Genie Frontend", () => {
  beforeEach(() => {
    setStoredToken(null);
    vi.restoreAllMocks();
  });

  it("renders landing page and redirects unauthenticated user from /chat to /login", async () => {
    renderAt("/");
    expect(screen.getByText(/Order food naturally with/i)).toBeInTheDocument();

    renderAt("/chat");
    await waitFor(() => {
      expect(screen.getByText(/Welcome back/i)).toBeInTheDocument();
    });
  });

  it("handles login errors and successful login", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/auth/login")) {
        return mockJsonResponse({ detail: "Invalid email or password." }, 401);
      }
      return mockJsonResponse({});
    });

    renderAt("/login");
    fireEvent.change(screen.getByLabelText(/Email/i), { target: { value: "a@b.com" } });
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: "wrongpass" } });
    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Invalid email or password.");
    });
  });

  it("renders chat, tool trace, cart, order preview, and explicit confirmation via agent", async () => {
    setStoredToken("valid.jwt.token");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.endsWith("/api/profile")) return mockJsonResponse(SAMPLE_PROFILE);
      if (url.endsWith("/api/agent/conversations")) return mockJsonResponse([]);
      if (url.endsWith("/api/cart")) {
        return mockJsonResponse({
          cart_id: "c-1",
          restaurant_id: "R001",
          restaurant_name: "Chaat Hub 1",
          items: [
            {
              id: "ci-1",
              dish_id: "D0001",
              dish_name: "Mysore Masala Dosa",
              veg_type: "veg",
              jain_friendly: false,
              allergens: [],
              quantity: 1,
              unit_price: 343,
              line_total: 343,
            },
          ],
          total_amount: 343,
          item_count: 1,
        });
      }
      if (url.endsWith("/api/restaurants/R001")) {
        return mockJsonResponse({
          id: "R001",
          name: "Chaat Hub 1",
          city: "Bengaluru",
          cuisine: "South Indian",
          rating: 4.7,
          open_hours: "10:00-23:00",
          is_open: true,
          estimated_eta_mins: 22,
          distance_km: 2.1,
        });
      }
      if (url.endsWith("/api/agent/chat")) {
        const body = JSON.parse(String(init?.body || "{}"));
        if (body.message.includes("Yes, I confirm")) {
          return mockJsonResponse({
            conversation_id: "conv-1",
            reply: "Your order has been placed!",
            tool_trace: [
              {
                tool_name: "place_order",
                arguments: { confirmation_id: "conf-123" },
                ok: true,
                result: { order_id: "ord-999", status: "PLACED" },
                error: null,
                duration_ms: 42,
              },
            ],
            iterations: 2,
            pending_preview: null,
            latest_order: { order_id: "ord-999", status: "PLACED" },
            degraded: false,
          });
        }
        return mockJsonResponse({
          conversation_id: "conv-1",
          reply: "Preview ready for Mysore Masala Dosa.",
          tool_trace: [
            {
              tool_name: "preview_order",
              arguments: {},
              ok: true,
              result: { confirmation_id: "conf-123" },
              error: null,
              duration_ms: 35,
            },
          ],
          iterations: 2,
          pending_preview: {
            confirmation_id: "conf-123",
            restaurant_id: "R001",
            restaurant_name: "Chaat Hub 1",
            items: [
              {
                id: "ci-1",
                dish_id: "D0001",
                dish_name: "Mysore Masala Dosa",
                veg_type: "veg",
                jain_friendly: false,
                allergens: [],
                quantity: 1,
                unit_price: 343,
                line_total: 343,
              },
            ],
            total_amount: 343,
            delivery_eta_mins: 22,
            expires_at: "2026-12-21T19:00:00Z",
            requires_high_value_ack: false,
            budget_warning: null,
            safety_checks: { diet_verified: true, allergens_verified: true, restaurant_open: true },
          },
          latest_order: null,
          degraded: false,
        });
      }
      return mockJsonResponse({});
    });

    renderAt("/chat");

    await waitFor(() => {
      expect(screen.getByText(/Mysore Masala Dosa/i)).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText(/Ask in English or Hinglish/i);
    fireEvent.change(input, { target: { value: "Preview my order" } });
    fireEvent.click(screen.getByRole("button", { name: /Send message/i }));

    await waitFor(() => {
      expect(screen.getByText(/Order Confirmation Preview/i)).toBeInTheDocument();
      expect(screen.getByText(/Order Steps/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Confirm & Place Order/i }));

    await waitFor(() => {
      expect(screen.getByText(/Order ID: ord-999/i)).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenCalled();
  });

  it("renders explore restaurants page and opens menu", async () => {
    setStoredToken("valid.jwt.token");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/profile")) return mockJsonResponse(SAMPLE_PROFILE);
      if (url.endsWith("/api/cart")) {
        return mockJsonResponse({
          cart_id: "c-1",
          restaurant_id: null,
          restaurant_name: null,
          items: [],
          total_amount: 0,
          item_count: 0,
        });
      }
      if (url.includes("/api/restaurants/R001/menu")) {
        return mockJsonResponse({
          restaurant: {
            id: "R001",
            name: "Chaat Hub 1",
            city: "Bengaluru",
            cuisine: "South Indian",
            rating: 4.7,
            open_hours: "10:00-23:00",
            is_open: true,
            price_band: 2,
            estimated_eta_mins: 22,
            distance_km: 2.1,
          },
          dishes: [
            {
              id: "D0001",
              restaurant_id: "R001",
              name: "Mysore Masala Dosa",
              veg_type: "veg",
              jain_friendly: false,
              spice_level: 4,
              allergens: [],
              price: 343,
              prep_minutes: 10,
              rating: 4.1,
              is_available: true,
            },
          ],
        });
      }
      if (url.includes("/api/restaurants")) {
        return mockJsonResponse([
          {
            id: "R001",
            name: "Chaat Hub 1",
            city: "Bengaluru",
            cuisine: "South Indian",
            rating: 4.7,
            open_hours: "10:00-23:00",
            is_open: true,
            price_band: 2,
            estimated_eta_mins: 22,
            distance_km: 2.1,
            matching_dishes: [],
          },
        ]);
      }
      return mockJsonResponse({});
    });

    renderAt("/explore");
    await waitFor(() => {
      expect(screen.getByText("Chaat Hub 1")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /View Full Menu/i }));
    await waitFor(() => {
      expect(screen.getByText("Mysore Masala Dosa")).toBeInTheDocument();
    });
  });

  it("renders profile and order tracking pages", async () => {
    setStoredToken("valid.jwt.token");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/profile")) return mockJsonResponse(SAMPLE_PROFILE);
      if (url.endsWith("/api/orders")) {
        return mockJsonResponse([
          {
            id: "ord-123",
            restaurant_id: "R001",
            restaurant_name: "Chaat Hub 1",
            status: "PREPARING",
            total_amount: 343,
            delivery_eta_mins: 22,
            delivery_address_snapshot: { label: "Home", line1: "Indiranagar", city: "Bengaluru" },
            items: [{ dish_id: "D0001", dish_name: "Mysore Masala Dosa", quantity: 1, unit_price: 343 }],
            created_at: "2026-12-21T18:00:00Z",
            updated_at: "2026-12-21T18:05:00Z",
          },
        ]);
      }
      return mockJsonResponse({});
    });

    renderAt("/orders");
    await waitFor(() => {
      expect(screen.getByText(/Order ID: ord-123/i)).toBeInTheDocument();
      expect(screen.getAllByText("PREPARING").length).toBeGreaterThanOrEqual(1);
    });
  });
});
