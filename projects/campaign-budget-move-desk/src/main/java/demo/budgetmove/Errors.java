package demo.budgetmove;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.filter.OncePerRequestFilter;

@RestControllerAdvice
class Errors {
    @ExceptionHandler
    ResponseEntity<Map<String, String>> refused(Refused e) {
        return ResponseEntity.status(e.status).body(Map.of("error", e.getMessage()));
    }

    @ExceptionHandler
    ResponseEntity<Map<String, String>> unreadable(HttpMessageNotReadableException e) {
        return ResponseEntity.badRequest().body(Map.of("error", "This could not be read. Whole numbers go in the minute and percent fields."));
    }

    @Component
    static class Limits extends OncePerRequestFilter {
        private static final int MAX_BODY = 200_000;

        @Override
        protected void doFilterInternal(HttpServletRequest q, HttpServletResponse a, FilterChain chain) throws ServletException, IOException {
            a.setHeader("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'");
            a.setHeader("X-Content-Type-Options", "nosniff");
            a.setHeader("Referrer-Policy", "no-referrer");
            if (q.getRequestURI().startsWith("/api")) a.setHeader("Cache-Control", "no-store");
            if (q.getContentLengthLong() > MAX_BODY) {
                stop(a, 413, "This is too large. Send at most 200 kB at a time.");
            } else if ("chunked".equalsIgnoreCase(q.getHeader("Transfer-Encoding"))) {
                stop(a, 411, "Send the length of the request.");
            } else {
                chain.doFilter(q, a);
            }
        }

        private static void stop(HttpServletResponse a, int status, String message) throws IOException {
            a.setStatus(status);
            a.setContentType("application/json");
            a.getWriter().write("{\"error\":\"" + message + "\"}");
        }
    }
}
