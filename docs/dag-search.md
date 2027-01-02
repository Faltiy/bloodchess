# Design note: a graph instead of a tree for MCTS

**Status:** design only (#105). It is about the optional MCTS mode of #109, which is a plain tree so far (section 4.33 of [writeup.md](writeup.md)). The normal alpha-beta search shares results through the transposition table and is not affected.

MCTS keeps its tree in memory. If two move orders reach the same position, a tree holds it twice and searches it twice. A directed acyclic graph (DAG) holds it once, with several parents. In chess, "the same position" is the hard part: the 50-move rule and repetitions depend on the way there.

## What others do

| Source | Same node if | Cycles |
|---|---|---|
| [MCGS, Czech et al.](https://arxiv.org/abs/2012.11045) | Same position and same step counter | Impossible: the counter never repeats on a path |
| [lc0, `dag_classic`](https://github.com/LeelaChessZero/lc0/tree/master/src/search/dag_classic) | Same hash of the last positions (how many is a setting) and the 50-move counter | Repetitions are looked up on the path and kept with the edge, not with the shared node |
| [KataGo](https://github.com/lightvector/KataGo/blob/master/docs/GraphSearch.md) (Go) | Same position, plus history where a cycle is near | A property of Go that chess does not have |

**A warning:** [one self-play project](https://arxiv.org/abs/2609.37447) merged chess positions only if castling, en passant, the 50-move counter and the relevant history were all equal. It avoided 0.02% of evaluations at 1,000 searches per move and 0.18% at 10,000, and was about 8% slower. That was with an untrained network, which spreads its search widely, so another search may share more.

## Which positions are one node

The key is **`Board.hash` and the 50-move counter**. The hash already covers the pieces, side to move, castling rights and a possible en passant capture.

**Why this graph has no cycles.** Every move does one of two things:

- A capture or pawn move sets the counter to 0. It can never be taken back: there is one piece fewer, or a pawn is further forward. So no later position equals an earlier one.
- Any other move raises the counter by 1. Until the next capture or pawn move, no two positions on a path have the same counter.

So no path meets the same key twice. Only two different positions with the same 64-bit hash could break this. As a guard, a path stops at `MAX_PLY`, and the last edge then counts as a draw without being saved.

**What this costs.** `1. Nf3 d5 2. g3` and `1. g3 d5 2. Nf3` reach the same pieces with the counter at 0 and 1, so they stay two nodes. Orders that differ only in quiet piece moves since the last capture or pawn move do merge.

**Not chosen: ignoring the counter while it is low,** as our transposition table does below 80 (`NEAR_FIFTY`). It would merge more, but then `Nf3 Nf6 Ng1 Ng8` leads back to its own ancestor. Cycles would have to be found on every path, and values would flow in circles.

## The 50-move rule

With the counter in the key, the rule belongs to the node and not to the path:

- At 100 the node is a draw, unless the side to move is checkmated. Mate comes first, as in `rules.outcome`.
- A proven mate below a node is right for all its parents, because they all arrive with the same counter.
- The evaluation may use the counter.

## Repetitions

Two paths can reach one node with the same counter but through different positions. A move from there may repeat a position on one path and not on the other. So a repetition belongs to the path:

1. **Check it on the way down,** with `rules.is_repetition` and the real game history, before entering the child.
2. **A repetition ends the visit as a draw at that edge.** The child's own value and visits stay as they are, and the child is not marked as a draw.
3. **Never use it as proof.** A draw by repetition must not make a parent "proven", or a path without the repetition would inherit it.

**What stays inexact:** the draw is averaged into the value of the edge's parent, and that node may be shared too. So another path can see a value that is slightly off. Only the full history in the key would avoid this, and then hardly anything merges, as the warning above shows. The root is always exact, since there is only one way to it. Measure the error by searching positions near a repetition as a graph and as a tree.

## Updating several parents

Each edge has its own number of visits. A node has its first evaluation `U`, and its value is worked out from its edges, as KataGo does:

```
N(node) = 1 + Σ N(edge)
Q(node) = (U + Σ N(edge) * Q(edge)) / N(node)
```

`Q(edge)` is the child's value seen from the parent, so with the sign turned. Edges that ended in a repetition add a draw for each such visit:

```
Q(edge) = -Q(child) * (N(edge) - R(edge)) / N(edge)     with R(edge) visits that were repetitions
```

- **Only the path that was walked is updated,** from the bottom up. Each node is worked out again from its children, so doing it twice changes nothing.
- **Other parents are out of date** until a visit passes through them. KataGo accepts this too. Updating all ancestors at once could cost far more than the visit itself.
- **PUCT uses the visits of the edge, not of the child.** Otherwise a child that is popular through another parent would look fully explored from here.
- **A child with more visits than the edge:** the visit may stop there and take the child's value. This is where a graph saves work. Start with it on, as KataGo does.
- **The move played** is the root's edge with the most visits.

## Memory

- Nodes sit in one array allocated at the start, and a hash table finds a node by its key. Children are numbers, not pointers.
- There is no counting of parents. When the array is full the search stops growing and only updates.
- After a move is played, everything reachable from the new root is marked and the rest is freed. Without cycles, this always ends.

## Tests to write with it

- In random games, no path in the graph meets a key twice, and a walk over the whole graph ends.
- `N(node) = 1 + Σ N(edge)` holds for every node after every search.
- Two nodes for the same pieces with the counter at 98 and at 0, where only the second still has time to win.
- Mate on the hundredth ply counts as mate.
- One node reached by two paths, where the same move repeats a position on only one of them: a draw there, and no draw on the other.
- With merging off, the graph gives the same visits as a plain tree.

## Before building it

Build #109 as a tree first. Then count how many of its nodes have the same key as another one. If that is only a few percent, a graph cannot pay for its bookkeeping, and this issue ends there.

**Counted on 2027-01-02:** 3.9% of the visited positions with 100,000 nodes a move (200 quiet positions), and 11.2% with 1,000,000 (40 of them). So a graph could only pay off in long searches, and the mode is far too weak for that to matter yet.
