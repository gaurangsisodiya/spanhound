# Ground Truth

Answer key for evaluating the incident-investigator agent on the OpenTelemetry demo shop.
The evidence comes from the saved incidents in [fixtures/](fixtures/), within the windows in [eval/incidents.csv](eval/incidents.csv).

| Flag | What the user sees | True failing service | What the trace shows | Evidence (error text or metric) |
|------|--------------------|----------------------|----------------------|---------------------------------|
| paymentFailure | checkout returns 422 | payment | deepest error span is `payment charge`, and no spans run after payment (no ship-order, EmptyCart or email) | `Payment request failed. Invalid token. demo.user_context.loyalty_level=gold` on both orders in the window |
| cartFailure | checkout hangs, then the proxy returns 504 after 15 s | cart | deepest error span is `cart POST /oteldemo.CartService/EmptyCart`; payment and ship-order had already succeeded | `Can't access cart storage. System.ApplicationException: Wasn't able to connect to redis`; the EmptyCart span lasts 123 s |
| productCatalogFailure | one product's page (`OLJCESPC7Z`) returns 500, other products load | product-catalog | deepest error span is `product-catalog oteldemo.ProductCatalogService/GetProduct` | `Error: Product Catalog Fail Feature Flag Enabled` on 17 of 133 GetProduct calls |
| adFailure | some ad requests (`/api/data`) return 500 | ad | deepest error span is `ad oteldemo.AdService/GetAds`, with no status message | `UNAVAILABLE` (gRPC status 14) on 23 of 200 GetAds calls; ad logs `GetAds Failed with status Status{code=UNAVAILABLE, description=null, cause=null}` |
| paymentUnreachable | checkout returns 500 | payment | deepest error span is checkout's Client call `oteldemo.PaymentService/Charge`; it has no child span and payment has no spans in the window, so the service it called is at fault (exception to the first rule below) | `name resolver error: produced zero addresses` on both orders in the window |
| intlShippingSlowdown | checkout succeeds but takes 10.3 s | shipping | no error spans; `shipping POST /ship-order` takes almost all of the checkout time | `POST /ship-order` lasts 10,080 ms |

## How to read this

- The true failing service is the service of the deepest span with an error.
- Slowness flags (`intlShippingSlowdown`) are found by span duration, not errors.

http://localhost:8080/jaeger/ui/trace/fd5c913f412f6a32a82a8b501f425d33

http://localhost:8080/jaeger/ui/trace/a17e3a296c059ac4f6959d90831e0b63