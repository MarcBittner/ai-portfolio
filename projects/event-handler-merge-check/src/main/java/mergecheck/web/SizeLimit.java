package mergecheck.web;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/** Refuses a request that is far larger than the three fields may be, before it is read into memory. */
@Component
public class SizeLimit extends OncePerRequestFilter {
    static final int MAX_BYTES = 200_000;

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain) throws ServletException, IOException {
        boolean unknown = request.getMethod().equals("POST") && request.getContentLengthLong() < 0;
        if (unknown || request.getContentLengthLong() > MAX_BYTES) {
            response.setStatus(413);
            response.setContentType("application/json");
            response.getWriter().write("{\"error\":\"This is too long for the bench.\"}");
            return;
        }
        chain.doFilter(request, response);
    }
}
