package drift.web;

import drift.cloud.Refused;
import org.springframework.dao.PessimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.Map;
import java.util.NoSuchElementException;

@RestControllerAdvice
class Errors {
    @ExceptionHandler(Refused.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    Map<String, String> refused(Refused e) {
        return Map.of("error", e.getMessage());
    }

    @ExceptionHandler(PessimisticLockingFailureException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    Map<String, String> busy(PessimisticLockingFailureException e) {
        return Map.of("error", "Somebody else is changing this right now. Try again in a moment.");
    }

    @ExceptionHandler(StateCheck.BadInput.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_ENTITY)
    Map<String, String> badInput(StateCheck.BadInput e) {
        return Map.of("error", e.getMessage());
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_ENTITY)
    Map<String, String> unreadable(HttpMessageNotReadableException e) {
        return Map.of("error", "The request could not be read. Check the values and try again.");
    }

    @ExceptionHandler(NoSuchElementException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    Map<String, String> missing(NoSuchElementException e) {
        return Map.of("error", String.valueOf(e.getMessage()));
    }
}
