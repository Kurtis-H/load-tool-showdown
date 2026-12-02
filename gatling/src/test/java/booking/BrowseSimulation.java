package booking;

import static io.gatling.javaapi.core.CoreDsl.*;
import static io.gatling.javaapi.http.HttpDsl.*;

import io.gatling.javaapi.core.*;
import io.gatling.javaapi.http.*;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Gatling: the shared scenario as an OPEN model, like k6. A fixed number of
 * journeys start every second (randomized, as real arrivals are), whether or
 * not earlier ones have finished.
 *
 * Gatling's own log is binary and its report format changes between versions,
 * so each request's response time is also recorded here and written as a plain
 * CSV, the way the Locust file does. compare.py then computes every tool's
 * percentiles with the same code.
 *
 *   mvn gatling:test -Dbase.url=http://127.0.0.1:8000 -Drate=20 -Dseconds=60 -Draw.csv=raw.csv
 */
public class BrowseSimulation extends Simulation {
  static final String BASE = System.getProperty("base.url", "http://127.0.0.1:8000");
  static final double RATE = Double.parseDouble(System.getProperty("rate", "20"));
  static final int SECONDS = Integer.parseInt(System.getProperty("seconds", "60"));
  static final String RAW_CSV = System.getProperty("raw.csv", "target/gatling-raw.csv");
  static final Queue<Long> TIMES = new ConcurrentLinkedQueue<>();

  HttpProtocolBuilder protocol = http.baseUrl(BASE).shareConnections();

  static ChainBuilder get(String name, String url) {
    return exec(http(name).get(url).check(status().is(200), responseTimeInMillis().saveAs("ms")))
        .exec(session -> {
          if (session.contains("ms")) {
            TIMES.add(session.getLong("ms"));
          }
          return session.remove("ms");
        });
  }

  ScenarioBuilder browse = scenario("browse")
      .exec(session -> session.set("event", ThreadLocalRandom.current().nextInt(1, 31)))
      .exec(get("list events", "/events?limit=20"))
      .exec(get("event", "/events/#{event}"))
      .exec(get("seats", "/events/#{event}/seats?status=available&limit=50"));

  {
    setUp(browse.injectOpen(constantUsersPerSec(RATE).during(SECONDS).randomized())).protocols(protocol);
  }

  @Override
  public void after() {
    List<String> lines = new ArrayList<>();
    lines.add("ms");
    for (Long ms : TIMES) {
      lines.add(ms.toString());
    }
    try {
      Path out = Path.of(RAW_CSV);
      if (out.getParent() != null) {
        Files.createDirectories(out.getParent());
      }
      Files.write(out, lines);
    } catch (IOException e) {
      throw new RuntimeException("could not write " + RAW_CSV, e);
    }
  }
}
