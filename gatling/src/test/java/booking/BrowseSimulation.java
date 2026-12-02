package booking;

import static io.gatling.javaapi.core.CoreDsl.*;
import static io.gatling.javaapi.http.HttpDsl.*;

import io.gatling.javaapi.core.*;
import io.gatling.javaapi.http.*;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Gatling: the shared scenario as an OPEN model, like k6. A fixed number of
 * journeys start every second (randomized, as real arrivals are), whether or
 * not earlier ones have finished.
 *
 *   mvn gatling:test -Dbase.url=http://127.0.0.1:8000 -Drate=20 -Dseconds=60
 */
public class BrowseSimulation extends Simulation {
  static final String BASE = System.getProperty("base.url", "http://127.0.0.1:8000");
  static final double RATE = Double.parseDouble(System.getProperty("rate", "20"));
  static final int SECONDS = Integer.parseInt(System.getProperty("seconds", "60"));

  HttpProtocolBuilder protocol = http.baseUrl(BASE).shareConnections();

  ScenarioBuilder browse = scenario("browse")
      .exec(session -> session.set("event", ThreadLocalRandom.current().nextInt(1, 31)))
      .exec(http("list events").get("/events?limit=20").check(status().is(200)))
      .exec(http("event").get("/events/#{event}").check(status().is(200)))
      .exec(http("seats").get("/events/#{event}/seats?status=available&limit=50").check(status().is(200)));

  {
    setUp(browse.injectOpen(constantUsersPerSec(RATE).during(SECONDS).randomized())).protocols(protocol);
  }
}
