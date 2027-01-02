package dev.sugawa.discordnotify.net;

import java.io.IOException;
import java.time.Duration;

/**
 * HTTP with plain sockets.
 * HttpURLConnection sends an unanswered POST again, or loses the body of a 401.
 */
final class SocketTransport implements Transport {
    @Override
    public HttpReply exchange(HttpCall call, Duration timeout) throws IOException, InterruptedException {
        try (Connection connection = new Connection()) {
            return TimeLimit.call(timeout, () -> {
                SocketConnector.open(connection, call.url());
                return HttpExchange.run(connection, call);
            });
        }
    }
}
