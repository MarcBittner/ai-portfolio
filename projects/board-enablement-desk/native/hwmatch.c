/* usage: hwmatch <modules.alias> ; modaliases on stdin, "<modalias>\t<module|->" on stdout */
#include <fnmatch.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_ALIASES 4096
#define MAX_LINE 512

struct alias {
    char pattern[256];
    char module[64];
};

static struct alias table[MAX_ALIASES];

int main(int argc, char **argv)
{
    char line[MAX_LINE];
    size_t n = 0;
    FILE *f;

    if (argc != 2) {
        fprintf(stderr, "usage: %s modules.alias\n", argv[0]);
        return 2;
    }
    f = fopen(argv[1], "r");
    if (!f) {
        perror(argv[1]);
        return 2;
    }
    while (n < MAX_ALIASES && fgets(line, sizeof line, f))
        if (sscanf(line, "alias %255s %63s", table[n].pattern, table[n].module) == 2)
            n++;
    fclose(f);

    while (fgets(line, sizeof line, stdin)) {
        const char *module = "-";

        line[strcspn(line, "\r\n")] = '\0';
        if (!line[0])
            continue;
        for (size_t i = 0; i < n; i++) {
            if (fnmatch(table[i].pattern, line, 0) == 0) {
                module = table[i].module;
                break;
            }
        }
        printf("%s\t%s\n", line, module);
    }
    return 0;
}
