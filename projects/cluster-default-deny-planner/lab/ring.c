/* Ranks on every node add their numbers once a second. Without the network between them this stops. */
#include <mpi.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(int argc, char **argv) {
  int rank, ranks, one = 1, sum, seconds = argc > 1 ? atoi(argv[1]) : 0;
  MPI_Init(&argc, &argv);
  MPI_Comm_rank(MPI_COMM_WORLD, &rank);
  MPI_Comm_size(MPI_COMM_WORLD, &ranks);
  for (int i = 0; i <= seconds; i++) {
    MPI_Allreduce(&one, &sum, 1, MPI_INT, MPI_SUM, MPI_COMM_WORLD);
    if (rank == 0) { printf("round %d of %d\n", i, seconds); fflush(stdout); }
    if (i < seconds) sleep(1);
  }
  MPI_Finalize();
  return 0;
}
