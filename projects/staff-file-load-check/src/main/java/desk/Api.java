package desk;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class Api {

    private final Loader loader;

    Api(Loader loader) {
        this.loader = loader;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @PostMapping("/api/s")
    Map<String, String> create() {
        return Map.of("id", loader.create());
    }

    @PostMapping("/api/s/{id}/reset")
    Map<String, String> reset(@PathVariable String id) {
        loader.reset(id);
        return Map.of("id", id);
    }

    @GetMapping("/api/s/{id}/preview")
    Loader.Result preview(@PathVariable String id, @RequestParam String file, @RequestParam int limit) {
        return loader.preview(id, file, limit);
    }

    @PostMapping("/api/s/{id}/load")
    Loader.Result load(@PathVariable String id, @RequestParam String file, @RequestParam int limit) {
        return loader.load(id, file, limit);
    }

    @GetMapping("/api/files/{name}.zip")
    ResponseEntity<byte[]> zip(@PathVariable String name) throws IOException {
        Loader.file(name);
        String folder = name.endsWith("-corrected") ? "normal" : name;
        var bytes = new ByteArrayOutputStream();
        try (var zip = new ZipOutputStream(bytes)) {
            for (String f : new String[] {"manifest.csv", "orgs.csv", "users.csv"}) {
                zip.putNextEntry(new ZipEntry(f));
                try (var in = new ClassPathResource("files/" + folder + "/" + f).getInputStream()) {
                    in.transferTo(zip);
                }
                zip.closeEntry();
            }
        }
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment().filename(name + ".zip").build().toString())
                .header(HttpHeaders.CONTENT_TYPE, "application/zip")
                .body(bytes.toByteArray());
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> refused(ResponseStatusException e) {
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("message", String.valueOf(e.getReason())));
    }
}
